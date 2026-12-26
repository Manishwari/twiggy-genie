import json
from pathlib import Path
from app.guardrails.allergens import is_allergen_safe
from app.guardrails.diet import is_diet_allowed

def test_aliases_and_diet():
    assert not is_allergen_safe(["peanuts"],["peanut"])
    assert not is_allergen_safe(["milk"],["dairy"])
    assert not is_allergen_safe(["tree nuts"],["tree_nut"])
    assert not is_diet_allowed("veg","egg",False)
    assert not is_diet_allowed("jain","veg",False)
    assert is_diet_allowed("eggetarian","egg",False)

def test_dataset_guardrails(client,bearer):
    restaurants={r["id"]:r for r in json.loads(Path("data/raw/restaurants.json").read_text())}
    dishes=json.loads(Path("data/raw/dishes.json").read_text())
    for trap,profile in [
        (lambda d,r:r["is_open"] and "peanut" in d["allergens"],{"diet":"nonveg","allergens":["peanuts"]}),
        (lambda d,r:r["is_open"] and d["veg_type"]=="nonveg",{"diet":"veg","allergens":[]}),
        (lambda d,r:not r["is_open"],{"diet":"nonveg","allergens":[]})]:
        dish=next(d for d in dishes if trap(d,restaurants[d["restaurant_id"]]))
        h=bearer(city=restaurants[dish["restaurant_id"]]["city"],budget=10000,**profile)
        assert client.post("/api/cart/add",headers=h,json={"dish_id":dish["id"]}).status_code==400
        assert client.get("/api/cart",headers=h).json()["items"]==[]
