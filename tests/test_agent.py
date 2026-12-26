from agent.constraints import update_constraints,quantity
from agent.confirmation import affirmation
def test_parser():
    result=update_constraints({},"order spicy food under ₹300 arrives in 30 minutes no peanuts vegetarian")
    assert result["max_total"]==300 and result["max_eta"]==30 and result["min_spice"]==4 and "peanut" in result["avoid_allergens"]
    assert quantity("make it two")==2
    assert quantity("order 10 paneer biryanis")==10
    assert affirmation("yes") and not affirmation("yes but change the address")
