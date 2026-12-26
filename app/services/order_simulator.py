from datetime import datetime, timezone

def calculate_order_status(created_at: datetime, current_status: str) -> str:
    if current_status in {"CANCELLED", "DELIVERED"}:
        return current_status
    now = datetime.now(timezone.utc)
    seconds = (now - created_at).total_seconds()
    stages = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    index = 4 if seconds >= 60 else 3 if seconds >= 40 else 2 if seconds >= 20 else 1 if seconds >= 10 else 0
    previous = stages.index(current_status) if current_status in stages else 0
    return stages[max(index, previous)]
