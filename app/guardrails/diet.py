def is_diet_allowed(user_diet: str, veg_type: str, jain_friendly: bool) -> bool:
    if user_diet == "veg":
        return veg_type == "veg"
    if user_diet == "jain":
        return veg_type == "veg" and jain_friendly is True
    if user_diet == "eggetarian":
        return veg_type in {"veg", "egg"}
    if user_diet == "nonveg":
        return veg_type in {"veg", "egg", "nonveg"}
    return False
