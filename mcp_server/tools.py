import uuid
from typing import Literal
from mcp.server.fastmcp import Context
from mcp_server.auth import authenticated
from mcp_server.schemas import Quantity,Price,Minutes,Spice,Rating,Band,Limit
from app.schemas.user import DietType
from app.schemas.restaurant import SearchFilters,RestaurantResponse
from app.schemas.dish import DishResponse
from app.schemas.cart import RequestConstraints,CartResponse
from app.schemas.order import OrderPreviewResponse,OrderResponse,ExtraConfirmationResponse
from app.services import restaurant_service,cart_service,confirmation_service,order_service

def constraints(max_total=None,max_eta=None,min_spice=None,max_spice=None,diet=None,avoid_allergens=None):
    return RequestConstraints(max_total=max_total,max_eta=max_eta,min_spice=min_spice,max_spice=max_spice,
                              diet=diet,avoid_allergens=avoid_allergens or [])

def register_tools(mcp):
    @mcp.tool()
    async def search_restaurants(ctx:Context,cuisine:str|None=None,query:str|None=None,restaurant_name:str|None=None,
        restaurant_id:str|None=None,min_rating:Rating=0,price_band:Band|None=None,max_price:Price|None=None,
        max_eta:Minutes|None=None,min_spice:Spice|None=None,max_spice:Spice|None=None,diet:DietType|None=None,
        veg_type:Literal["veg","egg","nonveg"]|None=None,avoid_allergens:list[str]|None=None,limit:Limit=20)->list[RestaurantResponse]:
        """Find open restaurants in your city and matching safe dishes. Query matches dish name; restaurant_name is separate. Prices in rupees; ETA in minutes. Descriptions are excluded."""
        f=SearchFilters(cuisine=cuisine,query=query,restaurant_name=restaurant_name,restaurant_id=restaurant_id,
            min_rating=min_rating,price_band=price_band,max_price=max_price,max_eta=max_eta,min_spice=min_spice,max_spice=max_spice,
            diet=diet,veg_type=veg_type,avoid_allergens=avoid_allergens or [],limit=limit)
        async with authenticated(ctx) as (db,user): return await restaurant_service.search_restaurants(db,user,f)

    @mcp.tool()
    async def get_menu(restaurant_id:str,ctx:Context,query:str|None=None,max_price:Price|None=None,max_eta:Minutes|None=None,
        min_spice:Spice|None=None,max_spice:Spice|None=None,diet:DietType|None=None,
        veg_type:Literal["veg","egg","nonveg"]|None=None,avoid_allergens:list[str]|None=None)->list[DishResponse]:
        """Return safe menu dishes for an open restaurant in the user's city."""
        f=SearchFilters(query=query,max_price=max_price,max_eta=max_eta,min_spice=min_spice,max_spice=max_spice,diet=diet,
                        veg_type=veg_type,avoid_allergens=avoid_allergens or [])
        async with authenticated(ctx) as (db,user): return await restaurant_service.get_menu(db,user,restaurant_id,f)

    @mcp.tool()
    async def add_to_cart(dish_id:str,ctx:Context,quantity:Quantity=1,max_total:Price|None=None,max_eta:Minutes|None=None,
        min_spice:Spice|None=None,max_spice:Spice|None=None,diet:DietType|None=None,avoid_allergens:list[str]|None=None)->CartResponse:
        """Add quantity to existing cart. Backend validates every dish and combined budget; stricter request constraints persist until cart is cleared."""
        async with authenticated(ctx) as (db,user):
            return await cart_service.add_to_cart(db,user,dish_id,quantity,constraints(max_total,max_eta,min_spice,max_spice,diet,avoid_allergens))

    @mcp.tool()
    async def view_cart(ctx:Context)->CartResponse:
        """View the authenticated user's cart, declared allergens, dietary labels, price and ETA."""
        async with authenticated(ctx) as (db,user): return await cart_service.view_cart(db,user)

    @mcp.tool()
    async def update_cart_item(dish_id:str,quantity:Quantity,ctx:Context,max_total:Price|None=None,max_eta:Minutes|None=None,
        min_spice:Spice|None=None,max_spice:Spice|None=None,diet:DietType|None=None,avoid_allergens:list[str]|None=None)->CartResponse:
        """Replace quantity with an exact number, not an increment."""
        async with authenticated(ctx) as (db,user):
            return await cart_service.update_cart_item(db,user,dish_id,quantity,constraints(max_total,max_eta,min_spice,max_spice,diet,avoid_allergens))

    @mcp.tool()
    async def swap_cart_item(old_dish_id:str,new_dish_id:str,ctx:Context,max_total:Price|None=None,max_eta:Minutes|None=None,
        min_spice:Spice|None=None,max_spice:Spice|None=None,diet:DietType|None=None,avoid_allergens:list[str]|None=None)->CartResponse:
        """Atomically replace a cart item with another safe dish, retaining quantity. Nothing changes on rejection."""
        async with authenticated(ctx) as (db,user):
            return await cart_service.swap_cart_item(db,user,old_dish_id,new_dish_id,constraints(max_total,max_eta,min_spice,max_spice,diet,avoid_allergens))

    @mcp.tool()
    async def remove_cart_item(dish_id:str,ctx:Context)->CartResponse:
        """Remove a dish from the authenticated user's cart."""
        async with authenticated(ctx) as (db,user): return await cart_service.remove_cart_item(db,user,dish_id)

    @mcp.tool()
    async def clear_cart(ctx:Context)->CartResponse:
        """Empty the user's cart and reset order-specific constraints."""
        async with authenticated(ctx) as (db,user): return await cart_service.clear_cart(db,user)

    @mcp.tool()
    async def preview_order(ctx:Context,max_total:Price|None=None,max_eta:Minutes|None=None,
        min_spice:Spice|None=None,max_spice:Spice|None=None,diet:DietType|None=None,avoid_allergens:list[str]|None=None)->OrderPreviewResponse:
        """Validate current cart and issue an expiring confirmation ID. Show preview to user and wait for yes."""
        async with authenticated(ctx) as (db,user):
            return await confirmation_service.preview_order(db,user,constraints(max_total,max_eta,min_spice,max_spice,diet,avoid_allergens))

    @mcp.tool()
    async def place_order(confirmation_id:uuid.UUID,ctx:Context,confirmed:bool=True,extra_confirmed:bool=False)->OrderResponse|ExtraConfirmationResponse:
        """After the user explicitly approves a specific preview, place the simulated order. The ID alone is the client's assertion of approval; never call without a human yes. Above Rs 2000 first call returns AWAITING_EXTRA_CONFIRMATION; ask again, then call with extra_confirmed=true."""
        async with authenticated(ctx) as (db,user):
            return await order_service.place_order(db,user,confirmation_id,confirmed,extra_confirmed)

    @mcp.tool()
    async def track_order(order_id:uuid.UUID,ctx:Context)->OrderResponse:
        """Track only the current user's order by ID."""
        async with authenticated(ctx) as (db,user): return await order_service.track_order(db,user,order_id)

    @mcp.tool()
    async def cancel_order(order_id:uuid.UUID,ctx:Context)->OrderResponse:
        """Cancel an eligible current user's order when explicitly requested. Before PREPARING only."""
        async with authenticated(ctx) as (db,user): return await order_service.cancel_order(db,user,order_id)

    @mcp.tool()
    async def order_history(ctx:Context)->list[OrderResponse]:
        """Return the authenticated user's recent orders."""
        async with authenticated(ctx) as (db,user): return await order_service.get_order_history(db,user)
