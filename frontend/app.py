import asyncio
import sys
import os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
load_dotenv()
import streamlit as st
import httpx
from agent.memory import Conversation
from frontend.api_client import api,tool,turn
from frontend.components.profile import form_fields
from frontend.components.chat import render_messages,render_trace
from frontend.components.cart import render_cart
from frontend.components.tracking import live_tracking

st.set_page_config(page_title="Twiggy Genie",page_icon="🍴",layout="wide")
st.markdown("<style>"+Path(__file__).with_name("styles.css").read_text()+"</style>",unsafe_allow_html=True)
st.title("Twiggy Genie")
st.caption("Safe food ordering through conversation · Competition simulator")

def error(exc):
    if isinstance(exc,httpx.HTTPStatusError):
        st.error(f"Request failed ({exc.response.status_code}): {exc.response.text[:300]}")
    else: st.error(f"{type(exc).__name__}: {str(exc)[:400]}")

def sign_in(token):
    profile=api("GET","/api/profile/me",token)
    st.session_state.update(token=token,profile=profile,conversation=Conversation(),cart=None,trace=[])

if "token" not in st.session_state:
    login,register,demo=st.tabs(["Sign in","Create account","Try demo"])
    with login:
        with st.form("login"):
            email=st.text_input("Email")
            password=st.text_input("Password",type="password")
            if st.form_submit_button("Sign in",type="primary"):
                try: sign_in(api("POST","/api/auth/login",json={"email":email,"password":password})["access_token"]);st.rerun()
                except Exception as exc: error(exc)
    with register:
        with st.form("register"):
            name=st.text_input("Name")
            email2=st.text_input("Email")
            password2=st.text_input("Password (at least 8 characters)",type="password")
            fields=form_fields("create")
            if st.form_submit_button("Create account",type="primary"):
                try:
                    api("POST","/api/auth/register",json={"name":name,"email":email2,"password":password2,**fields})
                    sign_in(api("POST","/api/auth/login",json={"email":email2,"password":password2})["access_token"])
                    st.rerun()
                except Exception as exc: error(exc)
    with demo:
        with st.form("demo"):
            profile=form_fields("demo",include_address=False)
            if st.form_submit_button("Start demo",type="primary"):
                try: sign_in(api("POST","/api/eval/token",json=profile)["token"]);st.rerun()
                except Exception as exc:error(exc)
    st.stop()

state=st.session_state.conversation
token=st.session_state.token
profile=st.session_state.profile
with st.sidebar:
    st.subheader("Your profile")
    st.write(profile["city"],"·",profile["diet"])
    st.write("Allergens:",", ".join(profile["allergens"]) or "none")
    st.write("Budget: ₹",profile["budget"])
    st.caption("Gemini available for flexible requests." if os.getenv("GOOGLE_API_KEY") else "Local rules mode — no LLM API key needed.")
    with st.expander("Edit profile"):
        with st.form("profile_edit"):
            fields=form_fields("edit",profile)
            if st.form_submit_button("Save profile"):
                try:
                    st.session_state.profile=api("PUT","/api/profile/me",token,json=fields)
                    state.pending=None;state.extra_stage=False;state.suggested=None;state.constraints={}
                    st.session_state.cart=None
                    st.rerun()
                except Exception as exc:error(exc)
    if st.button("Sign out"):
        for key in list(st.session_state): del st.session_state[key]
        st.rerun()

if st.session_state.cart is None:
    try: st.session_state.cart=asyncio.run(tool(token,"view_cart"))
    except Exception as exc:error(exc);st.stop()

left,right=st.columns([2,1],gap="large")
with left:
    render_messages(state.history)
    render_trace(st.session_state.trace)
    prompt=st.chat_input("Order spicy vegetarian food under ₹300…",max_chars=2000)
with right:
    render_cart(st.session_state.cart,state.pending,state.extra_stage)
    yes=no=False
    if state.pending:
        yes=st.button("Confirm again" if state.extra_stage else "Yes, place order",type="primary",use_container_width=True)
        no=st.button("No, not now",use_container_width=True)
    elif st.session_state.cart and st.session_state.cart["items"]:
        if st.button("Preview order",use_container_width=True): prompt="Preview my order"
    if st.button("Refresh cart",use_container_width=True):
        try: st.session_state.cart=asyncio.run(tool(token,"view_cart"));st.rerun()
        except Exception as exc:error(exc)
    live_tracking(token,state.last_order_id)

if yes: prompt="yes"
if no: prompt="no"
if prompt:
    with left:
        with st.chat_message("user"): st.write(prompt)
        with st.chat_message("assistant"):
            status=st.status("Genie is working…",expanded=True)
            content=st.empty()
            def event(kind,value):
                if kind=="tool":
                    status.write(value)
                    content.empty()
                else:
                    content.markdown(value)
            try:
                result=asyncio.run(turn(token,state,prompt,profile,event))
                status.update(label="Finished",state="complete")
                content.markdown(result.message)
                st.session_state.trace=result.trace
                if result.cart is not None: st.session_state.cart=result.cart
                else: st.session_state.cart=asyncio.run(tool(token,"view_cart"))
                st.rerun()
            except Exception as exc:
                status.update(label="Request failed",state="error")
                error(exc)
