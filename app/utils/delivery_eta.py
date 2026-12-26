import math

def calculate_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (lat1, lng1, lat2, lng2))
    a = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lng2-lng1)/2)**2
    a = max(0.0, min(1.0, a))
    return 6371 * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def calculate_delivery_eta(prep_minutes: int, distance_km: float) -> int:
    return prep_minutes + math.ceil(distance_km / 20 * 60)
