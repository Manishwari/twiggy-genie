import re
from app.guardrails.allergens import normalize_allergen

NUMBER_WORDS={"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9,"ten":10}
NUMBER=r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
ALLERGENS=r"peanuts?|groundnuts?|tree[ _]nuts?|nuts?|cashews?|almonds?|walnuts?|dairy|milk|eggs?|soya?|soybeans?|gluten|wheat|sesame|shellfish|prawns?|fish"
def number(value):
    return int(value) if value.isdigit() else NUMBER_WORDS.get(value,1)

def quantity(text):
    patterns=[rf"(?:make (?:it|them)|quantity(?: to)?|change (?:it|quantity) to)\s+{NUMBER}\b",
              rf"\bfor\s+{NUMBER}\b",rf"^\s*(?:please\s+)?(?:order|add|get(?: me)?|give me)\s+{NUMBER}\b",rf"^\s*{NUMBER}\s+"]
    for pattern in patterns:
        m=re.search(pattern,text,re.I)
        if m: return number(m.group(1).lower())
    return 1

def update_constraints(old,text):
    result=dict(old or {})
    lower=text.casefold()
    for match in re.finditer(r"(?:under|below|within|budget(?: of| is)?|maximum|max|at most|up to|no more than)\s*(?:₹|rs\.?\s*)?\s*(\d[\d,]*)(?![\d.,])",lower):
        if re.match(r"\s*(?:min(?:ute)?s?)\b",lower[match.end():]): continue
        value=int(match.group(1).replace(",",""))
        if value>0: result["max_total"]=value
        break
    match=re.search(r"(?:within|in|under|below|at most|arrives? in)\s*(\d+)\s*(?:minutes?|mins?)\b",lower)
    if match and int(match.group(1))>0: result["max_eta"]=int(match.group(1))
    if re.search(r"\bjain\b",lower): result["diet"]="jain"
    elif re.search(r"\b(?:eggetarian|egg vegetarian)\b",lower): result["diet"]="eggetarian"
    elif re.search(r"\b(?:non[ -]?veg(?:etarian)?)\b",lower): result["diet"]="nonveg"
    elif re.search(r"\b(?:veg|vegetarian)\b",lower): result["diet"]="veg"
    matches=re.findall(r"(?:\bno\b|without|avoid|allergic to|allergy to)\s+("+ALLERGENS+r")\b",lower)
    matches+=re.findall(r"\b("+ALLERGENS+r")[ -]free\b",lower)
    if matches:
        result["avoid_allergens"]=sorted(set(result.get("avoid_allergens",[])+[normalize_allergen(x) for x in matches]))
    if "less spicy" in lower or "not spicy" in lower or "mild" in lower:
        result.pop("min_spice",None)
        result["max_spice"]=2
    elif "spicy" in lower:
        result.pop("max_spice",None)
        result["min_spice"]=4
    return result
