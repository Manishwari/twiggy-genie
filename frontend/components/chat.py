import streamlit as st

def render_messages(history):
    for message in history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

def render_trace(trace):
    if trace:
        with st.expander("Tool-call trace",expanded=False):
            for call in trace:
                st.write(("✓ " if call["ok"] else "✗ ")+call["tool"]+f' · {call["latency_ms"]} ms')
                if not call["ok"]: st.caption(call.get("error","Rejected"))
