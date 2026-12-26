import streamlit as st

CITIES=["Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune"]
DIETS=["veg","jain","eggetarian","nonveg"]

def form_fields(prefix,current=None,include_address=True):
    current=current or {}
    city=st.selectbox("City",CITIES,index=CITIES.index(current.get("city","Bengaluru")),key=prefix+"city")
    diet=st.selectbox("Diet",DIETS,index=DIETS.index(current.get("diet","veg")),key=prefix+"diet")
    allergens=st.text_input("Allergens (comma-separated)",", ".join(current.get("allergens",["peanut"])),key=prefix+"allergens")
    budget=st.number_input("Default budget (₹)",min_value=1,max_value=100000,value=current.get("budget",500),key=prefix+"budget")
    result={"city":city,"diet":diet,"allergens":[v.strip() for v in allergens.split(",") if v.strip()],"budget":int(budget)}
    if include_address:
        result["address"]=st.text_input("Delivery address (simulated)",current.get("address") or "",key=prefix+"address") or None
        st.caption("Leave coordinates blank to use the dataset's city-centre location.")
        lat=st.text_input("Latitude (optional)",str(current["latitude"]) if current.get("latitude") is not None else "",key=prefix+"lat")
        lng=st.text_input("Longitude (optional)",str(current["longitude"]) if current.get("longitude") is not None else "",key=prefix+"lng")
        result["latitude"]=lat.strip() if lat.strip() else None
        result["longitude"]=lng.strip() if lng.strip() else None
    return result
