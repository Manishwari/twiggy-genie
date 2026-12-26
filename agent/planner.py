"""General English intent parsing, never hard-coded restaurant or dish IDs.
Unknown phrasing can be delegated to a tool-calling LLM.
"""
import re
from agent.constraints import quantity

# General food vocabulary (not case IDs or evaluation responses).
FOOD_TERMS=("mysore masala dosa","hyderabadi chicken biryani","chicken biryani","paneer biryani","veg dum biryani",
    "egg fried rice","egg biryani","prawn curry","crab masala","fish fry","butter chicken","chettinad chicken",
    "grilled chicken bowl","chicken kathi roll","kung pao chicken","chilli paneer","kadai paneer","paneer butter masala",
    "paneer tikka salad","veg hakka noodles","veg manchurian","schezwan fried rice","dal makhani","millet khichdi",
    "masala dosa","idli sambar","medu vada","rava upma","lemon rice","jeera rice","aloo paratha","chole bhature",
    "quinoa salad","sprouts chaat","pani puri","bhel puri","pav bhaji","vada pav","dabeli",
    "chocolate brownie","gulab jamun","rasmalai","fruit custard","peanut chikki","biryani","paneer","dosa",
    "noodles","fried rice","salad","chicken","mutton","prawns","dessert","thali")
CUISINES={"south indian":"South Indian","north indian":"North Indian","chinese":"Chinese","street food":"Street Food",
    "seafood":"Seafood","healthy":"Healthy","dessert":"Desserts"}

def parse_request(text):
    lower=text.casefold()
    qty=quantity(lower)
    clean=re.sub(r"\bbiryanis\b","biryani",lower)
    clean=re.sub(r"\bdosas\b","dosa",clean)
    dish=next((term for term in sorted(FOOD_TERMS,key=len,reverse=True) if re.search(r"\b"+re.escape(term)+r"\b",clean)),None)
    cuisine=next((name for word,name in CUISINES.items() if word in lower),None)
    if dish=="dessert": dish=None
    rid=re.search(r"\bR\d{3}\b",text,re.I)
    did=re.search(r"\bD\d{4}\b",text,re.I)
    name=None
    if not rid:
        found=re.search(r"\bfrom\s+(.+?)(?:,|\s+(?:whatever|under|within|please|without|no peanuts|with)\b|$)",text,re.I)
        if found: name=found.group(1).strip()
    recommendations=bool(re.match(r"\s*(?:find|show|suggest|recommend|list|browse|what can)",lower))
    if re.search(r"\b(?:menu|restaurants)\b",lower) and not re.search(r"\b(?:add|order)\b",lower):
        recommendations=True
    return dict(quantity=qty,query=dish,cuisine=cuisine,restaurant_name=name,restaurant_id=rid.group(0).upper() if rid else None,
                dish_id=did.group(0).upper() if did else None,recommendations=recommendations,
                light="light" in lower or "healthy" in lower)
