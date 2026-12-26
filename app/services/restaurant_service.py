from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import select
from app.models.restaurant import Restaurant
from app.models.dish import Dish
from app.schemas.restaurant import SearchFilters, RestaurantResponse
from app.schemas.dish import DishResponse
from app.guardrails.diet import is_diet_allowed
from app.guardrails.allergens import is_allergen_safe
from app.guardrails.prompt_injection import public_restaurant_fields
from app.utils.delivery_eta import calculate_distance, calculate_delivery_eta

def distance_for(user,restaurant):
    return calculate_distance(user.latitude,user.longitude,restaurant.lat,restaurant.lng)

def dish_response(dish, distance):
    return DishResponse(id=dish.id, restaurant_id=dish.restaurant_id, name=dish.name,
        veg_type=dish.veg_type,jain_friendly=dish.jain_friendly,spice_level=dish.spice_level,
        allergens=dish.allergens,price=dish.price,prep_minutes=dish.prep_minutes,rating=float(dish.rating),
        estimated_delivery_minutes=calculate_delivery_eta(dish.prep_minutes,distance))

def is_candidate(dish, user, filters, distance):
    if not is_diet_allowed(user.diet,dish.veg_type,dish.jain_friendly):
        return False
    if filters.diet and not is_diet_allowed(filters.diet,dish.veg_type,dish.jain_friendly):
        return False
    if filters.veg_type and dish.veg_type != filters.veg_type:
        return False
    if not is_allergen_safe(user.allergens + filters.avoid_allergens,dish.allergens):
        return False
    # A dish may be quoted for an explicitly larger order but never added past budget.
    price = min(Decimal(user.budget), Decimal(str(filters.max_price))) if filters.max_price is not None else Decimal(user.budget)
    if dish.price > price:
        return False
    if filters.query and filters.query.casefold() not in dish.name.casefold():
        return False
    if filters.min_spice is not None and dish.spice_level < filters.min_spice:
        return False
    if filters.max_spice is not None and dish.spice_level > filters.max_spice:
        return False
    if filters.max_eta is not None and calculate_delivery_eta(dish.prep_minutes,distance)>filters.max_eta:
        return False
    return True

async def search_restaurants(db,user,filters: SearchFilters | None = None):
    f = filters or SearchFilters()
    stmt = select(Restaurant,Dish).join(Dish,Dish.restaurant_id==Restaurant.id).where(
        Restaurant.city==user.city,Restaurant.is_open.is_(True),Restaurant.rating>=f.min_rating)
    if f.cuisine:
        stmt=stmt.where(Restaurant.cuisine.ilike(f"%{f.cuisine}%"))
    if f.restaurant_id:
        stmt=stmt.where(Restaurant.id==f.restaurant_id.upper())
    if f.restaurant_name:
        stmt=stmt.where(Restaurant.name.ilike(f"%{f.restaurant_name}%"))
    if f.price_band is not None:
        stmt=stmt.where(Restaurant.price_band==f.price_band)
    rows=(await db.execute(stmt)).all()
    grouped={}
    for restaurant,dish in rows:
        dist=distance_for(user,restaurant)
        if not is_candidate(dish,user,f,dist):
            continue
        if restaurant.id not in grouped:
            grouped[restaurant.id] = RestaurantResponse(**public_restaurant_fields(restaurant),distance_km=round(dist,2))
        grouped[restaurant.id].matching_dishes.append(dish_response(dish,dist))
    result=list(grouped.values())
    for item in result:
        item.matching_dishes.sort(key=lambda d:(d.price,-d.rating,d.id))
        item.estimated_delivery_minutes=min(d.estimated_delivery_minutes for d in item.matching_dishes)
    result.sort(key=lambda r:(-r.rating,r.estimated_delivery_minutes,r.id))
    return result[:f.limit]

async def get_menu(db,user,restaurant_id,filters: SearchFilters | None = None):
    restaurant=await db.get(Restaurant,restaurant_id.upper())
    if not restaurant or restaurant.city != user.city:
        raise HTTPException(404,"Restaurant not found in your city")
    if not restaurant.is_open:
        raise HTTPException(400,"Restaurant is closed")
    f=filters or SearchFilters()
    distance=distance_for(user,restaurant)
    rows=(await db.scalars(select(Dish).where(Dish.restaurant_id==restaurant.id))).all()
    return sorted([dish_response(d,distance) for d in rows if is_candidate(d,user,f,distance)],
                  key=lambda d:(d.price,-d.rating,d.id))
