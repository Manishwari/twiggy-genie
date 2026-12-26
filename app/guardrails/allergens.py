"""Checks dataset labels, not cross-contamination or real-world safety."""
ALIASES = {
    "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "eggs": "egg", "tree nuts": "tree nut", "tree_nuts": "tree nut",
    "tree_nut": "tree nut", "nuts": "nut", "dairy": "milk",
    "milk products": "milk", "soybean": "soy", "soybeans": "soy",
    "soya": "soy", "sesame seeds": "sesame", "shellfish": "shellfish",
    "prawns": "shrimp", "prawn": "shrimp",
    "almonds": "almond", "cashews": "cashew", "walnuts": "walnut",
    "pistachios": "pistachio", "hazelnuts": "hazelnut", "pecans": "pecan",
}
TREE_NUTS = {"almond", "cashew", "walnut", "pistachio", "hazelnut",
             "pecan", "macadamia", "brazil nut", "tree nut"}
SHELLFISH = {"shrimp", "crab", "lobster", "shellfish", "mollusc", "clam"}

def normalize_allergen(value: str) -> str:
    text = " ".join(value.lower().strip().replace("_", " ").split())
    return ALIASES.get(text, text)

def labels(values):
    result = set()
    for value in values:
        text = normalize_allergen(value)
        if text:
            result.add(text)
    return result

def is_allergen_safe(user_allergens: list[str], dish_allergens: list[str] | None) -> bool:
    if not user_allergens:
        return True
    if dish_allergens is None:
        return False
    user, dish = labels(user_allergens), labels(dish_allergens)
    if user & dish:
        return False
    if "nut" in user and dish & (TREE_NUTS | {"nut", "peanut"}):
        return False
    if "nut" in dish and user & (TREE_NUTS | {"nut", "peanut"}):
        return False
    if "tree nut" in user and dish & TREE_NUTS:
        return False
    if "tree nut" in dish and user & TREE_NUTS:
        return False
    if "shellfish" in user and dish & SHELLFISH:
        return False
    if "shellfish" in dish and user & SHELLFISH:
        return False
    return True
