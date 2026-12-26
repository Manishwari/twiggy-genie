import streamlit as st

def render_cart(cart,pending,extra=False):
    st.subheader("Your cart")
    if not cart or not cart["items"]:
        st.info("Your basket is empty.")
        return
    for item in cart["items"]:
        with st.container(border=True):
            st.write(f'**{item["dish_name"]}**')
            st.caption(f'{item["quantity"]} × ₹{item["unit_price"]} · Spice {item["spice_level"]}/5 · {item["estimated_delivery_minutes"]} min')
            st.caption(f'{item["veg_type"]} · Declared allergens: {", ".join(item["allergens"]) or "none listed"}')
            st.write(f'₹{item["subtotal"]}')
    st.metric("Total",f'₹{cart["total_amount"]}')
    st.caption(f'Profile budget ₹{cart["budget"]} · Remaining ₹{cart["remaining_budget"]}')
    if cart.get("estimated_delivery_minutes") is not None:
        st.caption(f'Estimated delivery: {cart["estimated_delivery_minutes"]} min')
    if pending:
        st.success("Validated preview")
        st.write("Deliver to:",pending["delivery_address"])
        st.write("Expires:",pending["expires_at"])
        if extra:
            st.warning("Second confirmation required — total exceeds ₹2,000.")
        elif pending["requires_extra_confirmation"]:
            st.warning("Two approvals are required for this order.")
    st.caption("Allergen labels come from the competition dataset; not a real-world cross-contact guarantee.")
