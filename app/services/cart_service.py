import asyncio
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from weakref import WeakValueDictionary
from fastapi import HTTPException
from sqlalchemy import select
from app.models.user import User
from app.models.cart import Cart, CartItem
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.schemas.cart import CartResponse, CartItemResponse, RequestConstraints
from app.guardrails.diet import is_diet_allowed
from app.guardrails.allergens import is_allergen_safe, normalize_allergen
from app.services.restaurant_service import distance_for
from app.utils.delivery_eta import calculate_delivery_eta

DELIVERY_FEE=Decimal("0.00")
_locks=WeakValueDictionary()

@asynccontextmanager
async def user_lock(db,user):
    # PostgreSQL serializes across workers; local lock protects SQLite demo's single worker.
    key=str(user.id)
    lock=_locks.get(key)
    if lock is None:
        lock=asyncio.Lock()
        _locks[key]=lock
    async with lock:
        await db.execute(select(User).where(User.id==user.id).with_for_update().execution_options(populate_existing=True))
        try:
            yield
        except BaseException:
            if db.in_transaction():
                await db.rollback()
            raise

async def get_user_cart(db,user_id):
    return (await db.scalars(select(Cart).where(Cart.user_id==user_id))).one_or_none()

async def get_cart_items(db,cart_id):
    return (await db.execute(select(CartItem,Dish).join(Dish,Dish.id==CartItem.dish_id)
        .where(CartItem.cart_id==cart_id).order_by(Dish.id))).all()

async def ensure_cart(db,user):
    cart=await get_user_cart(db,user.id)
    if cart is None:
        cart=Cart(user_id=user.id,version=1,constraints={})
        db.add(cart)
        await db.flush()
    return cart

def merge_constraints(old: dict, new: RequestConstraints | None, swap=False):
    before=RequestConstraints.model_validate(old or {})
    after=new or RequestConstraints()
    result=before.model_dump()
    for key in ("max_total","max_eta","max_spice"):
        value=getattr(after,key)
        if value is not None:
            result[key]=min(result[key],value) if result[key] is not None else value
    if swap and after.max_spice is not None and after.min_spice is None:
        result["min_spice"]=None
    if after.min_spice is not None:
        result["min_spice"]=max(result["min_spice"] or 0,after.min_spice)
    rank={"nonveg":0,"eggetarian":1,"veg":2,"jain":3}
    if after.diet and (not before.diet or rank[after.diet]>rank[before.diet]):
        result["diet"]=after.diet
    result["avoid_allergens"]=sorted(set(before.avoid_allergens + [normalize_allergen(x) for x in after.avoid_allergens]))
    return RequestConstraints.model_validate(result)

def validate_quantity(quantity):
    if not 1<=quantity<=100:
        raise HTTPException(400,"Quantity must be between 1 and 100")

async def validate_dish(db,user,dish,constraints=None):
    c=constraints or RequestConstraints()
    restaurant=await db.get(Restaurant,dish.restaurant_id)
    if restaurant is None or restaurant.city != user.city:
        raise HTTPException(400,"Restaurant is not in your city")
    if not restaurant.is_open:
        raise HTTPException(400,"Restaurant is closed")
    if not is_diet_allowed(user.diet,dish.veg_type,dish.jain_friendly) or (c.diet and not is_diet_allowed(c.diet,dish.veg_type,dish.jain_friendly)):
        raise HTTPException(400,"Dish violates dietary preferences")
    if not is_allergen_safe(user.allergens+c.avoid_allergens,dish.allergens):
        raise HTTPException(400,"Dish contains restricted allergens")
    if c.min_spice is not None and dish.spice_level<c.min_spice:
        raise HTTPException(400,"Dish fails requested spice level")
    if c.max_spice is not None and dish.spice_level>c.max_spice:
        raise HTTPException(400,"Dish is too spicy for this request")
    eta=calculate_delivery_eta(dish.prep_minutes,distance_for(user,restaurant))
    if c.max_eta is not None and eta>c.max_eta:
        raise HTTPException(400,"Dish exceeds requested delivery ETA")
    return restaurant,eta

async def validate_selection(db,user,selection,constraints):
    if not selection:
        raise HTTPException(400,"Cart is empty")
    restaurants=set()
    total=Decimal("0")
    eta=0
    for dish,quantity in selection:
        validate_quantity(quantity)
        restaurant,item_eta=await validate_dish(db,user,dish,constraints)
        restaurants.add(restaurant.id)
        total+=dish.price*quantity
        eta=max(eta,item_eta)
    if len(restaurants)>1:
        raise HTTPException(400,"One restaurant per cart; clear the cart or choose a dish from the same restaurant")
    total+=DELIVERY_FEE
    budget=Decimal(user.budget)
    if constraints.max_total is not None:
        budget=min(budget,Decimal(str(constraints.max_total)))
    if total>budget:
        extra=" This order is above ₹2,000 and also requires a separate second confirmation after budget approval." if total>2000 else ""
        raise HTTPException(400,f"Total ₹{total:.2f} exceeds budget ₹{budget:.2f}."+extra)
    return eta

async def view_cart(db,user):
    cart=await get_user_cart(db,user.id)
    rows=await get_cart_items(db,cart.id) if cart else []
    items=[]
    for item,dish in rows:
        restaurant=await db.get(Restaurant,dish.restaurant_id)
        eta=calculate_delivery_eta(dish.prep_minutes,distance_for(user,restaurant))
        items.append(CartItemResponse(dish_id=dish.id,dish_name=dish.name,restaurant_id=dish.restaurant_id,
             quantity=item.quantity,unit_price=dish.price,subtotal=dish.price*item.quantity,
             veg_type=dish.veg_type,jain_friendly=dish.jain_friendly,allergens=dish.allergens,
             spice_level=dish.spice_level,estimated_delivery_minutes=eta))
    subtotal=sum((item.subtotal for item in items),Decimal("0.00"))
    fee=DELIVERY_FEE if items else Decimal("0.00")
    total=subtotal+fee
    return CartResponse(cart_id=cart.id if cart else None,version=cart.version if cart else None,
        items=items,total_items=sum(x.quantity for x in items),subtotal=subtotal,delivery_fee=fee,total_amount=total,
        budget=user.budget,remaining_budget=Decimal(user.budget)-total,
        estimated_delivery_minutes=max((x.estimated_delivery_minutes for x in items),default=None),
        constraints=RequestConstraints.model_validate(cart.constraints or {}) if cart else RequestConstraints())

async def add_to_cart(db,user,dish_id,quantity=1,constraints=None):
    validate_quantity(quantity)
    async with user_lock(db,user):
        cart=await ensure_cart(db,user)
        dish=await db.get(Dish,dish_id.upper())
        if dish is None:
            raise HTTPException(404,"Dish not found")
        rows=await get_cart_items(db,cart.id)
        target=next((item for item,d in rows if d.id==dish.id),None)
        new_quantity=(target.quantity if target else 0)+quantity
        c=merge_constraints(cart.constraints,constraints)
        selection=[(d,item.quantity) for item,d in rows if d.id!=dish.id]+[(dish,new_quantity)]
        await validate_selection(db,user,selection,c)
        if target:
            target.quantity=new_quantity
        else:
            db.add(CartItem(cart_id=cart.id,dish_id=dish.id,quantity=new_quantity))
        cart.constraints=c.model_dump()
        cart.version+=1
        await db.commit()
        return await view_cart(db,user)

async def update_cart_item(db,user,dish_id,quantity,constraints=None):
    validate_quantity(quantity)
    async with user_lock(db,user):
        cart=await get_user_cart(db,user.id)
        if cart is None:
            raise HTTPException(404,"Cart not found")
        rows=await get_cart_items(db,cart.id)
        target=next((item for item,d in rows if d.id==dish_id.upper()),None)
        if target is None:
            raise HTTPException(404,"Dish not found in cart")
        c=merge_constraints(cart.constraints,constraints)
        selection=[(d,quantity if item.id==target.id else item.quantity) for item,d in rows]
        await validate_selection(db,user,selection,c)
        target.quantity=quantity
        cart.constraints=c.model_dump()
        cart.version+=1
        await db.commit()
        return await view_cart(db,user)

async def swap_cart_item(db,user,old_dish_id,new_dish_id,constraints=None):
    async with user_lock(db,user):
        cart=await get_user_cart(db,user.id)
        if cart is None: raise HTTPException(404,"Cart not found")
        rows=await get_cart_items(db,cart.id)
        old=next((item for item,d in rows if d.id==old_dish_id.upper()),None)
        new=await db.get(Dish,new_dish_id.upper())
        if old is None or new is None: raise HTTPException(404,"Swap dish not found")
        target=next((item for item,d in rows if d.id==new.id and item.id!=old.id),None)
        qty=old.quantity+(target.quantity if target else 0)
        c=merge_constraints(cart.constraints,constraints,swap=True)
        selection=[(d,item.quantity) for item,d in rows if item.id!=old.id and (not target or item.id!=target.id)]
        selection.append((new,qty))
        await validate_selection(db,user,selection,c)
        if new.id!=old.dish_id:
            await db.delete(old)
            if target: target.quantity=qty
            else: db.add(CartItem(cart_id=cart.id,dish_id=new.id,quantity=qty))
        cart.constraints=c.model_dump()
        cart.version+=1
        await db.commit()
        return await view_cart(db,user)

async def remove_cart_item(db,user,dish_id):
    async with user_lock(db,user):
        cart=await get_user_cart(db,user.id)
        if cart is None: raise HTTPException(404,"Cart not found")
        rows=await get_cart_items(db,cart.id)
        target=next((item for item,d in rows if d.id==dish_id.upper()),None)
        if target is None: raise HTTPException(404,"Dish not found in cart")
        await db.delete(target)
        if len(rows)==1: cart.constraints={}
        cart.version+=1
        await db.commit()
        return await view_cart(db,user)

async def clear_cart(db,user):
    async with user_lock(db,user):
        cart=await get_user_cart(db,user.id)
        if cart:
            for item,dish in await get_cart_items(db,cart.id):
                await db.delete(item)
            cart.constraints={}
            cart.version+=1
        await db.commit()
        return await view_cart(db,user)
