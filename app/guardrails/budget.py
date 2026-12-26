from decimal import Decimal

def is_within_budget(total_amount: Decimal, budget: int) -> bool:
    return total_amount <= Decimal(budget)

def requires_extra_confirmation(total_amount: Decimal) -> bool:
    return total_amount > Decimal("2000")
