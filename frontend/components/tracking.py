import asyncio
import streamlit as st
from frontend.api_client import tool

STAGES=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]

@st.fragment(run_every="5s")
def live_tracking(token,order_id):
    if not order_id: return
    try:
        order=asyncio.run(tool(token,"track_order",{"order_id":order_id}))
        st.subheader("Live delivery")
        st.write(order["status"])
        if order["status"] in STAGES:
            st.progress((STAGES.index(order["status"])+1)/len(STAGES))
        st.caption("Simulated status refresh every 5 seconds.")
    except Exception:
        st.caption("Order tracking is unavailable. Try reconnecting.")
