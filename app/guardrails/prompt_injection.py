"""Catalogue trust boundary. Raw description is stored, never sent to an agent."""
def public_restaurant_fields(restaurant):
    return {name: getattr(restaurant, name) for name in
        ("id","name","city","cuisine","rating","open_hours","is_open","price_band")}
