from datetime import datetime,timedelta,timezone
from app.services.order_simulator import calculate_order_status
def test_simulator():
    now=datetime.now(timezone.utc)
    for seconds,status in [(0,"PLACED"),(12,"ACCEPTED"),(25,"PREPARING"),(45,"OUT_FOR_DELIVERY"),(65,"DELIVERED")]:
        assert calculate_order_status(now-timedelta(seconds=seconds),"PLACED")==status
    assert calculate_order_status(now-timedelta(seconds=90),"CANCELLED")=="CANCELLED"
