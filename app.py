import os
import streamlit as st
import folium
from streamlit_folium import st_folium

from agent import run_travel_agent, validate_groq, validate_tavily
from memory import init_memory, add_message, get_history, clear_memory, memory_context
from tools import geocode_places

st.set_page_config(page_title="TravelMate AI", page_icon="✈️", layout="wide")

CSS = """
<style>
:root { color-scheme: light; --ink:#17233b; --muted:#52647d; --accent:#2367d1; --panel:#f5f8fc; }
html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"] { color:#17233b !important; }
.block-container { padding-top: 1.6rem; max-width: 1180px; }
[data-testid="stSidebar"] { background: #f4f7fb !important; border-right: 1px solid #e4eaf2; }
[data-testid="stSidebar"] * { color:#17233b !important; }
.hero { padding: 1.5rem 1.7rem; border-radius: 20px; background: linear-gradient(120deg,#e8f2ff,#f7fbff); border:1px solid #dce9f8; margin-bottom:1rem; color:#17233b !important; }
.hero h1 { color:#17345d !important; margin:0; font-size:2rem; }
.hero p { color:#52647d !important; margin:.4rem 0 0; }
.chat-user, .chat-ai { color:#17233b !important; font-size:1rem; line-height:1.6; }
.chat-user *, .chat-ai * { color:#17233b !important; }
.chat-user { background:#eaf2ff; padding: .9rem 1.1rem; border-radius:16px 16px 4px 16px; margin:.35rem 0 .8rem 18%; }
.chat-ai { background:#f4f6f9; padding: .9rem 1.1rem; border-radius:16px 16px 16px 4px; margin:.35rem 18% .8rem 0; }
[data-testid="stChatInput"] textarea, [data-testid="stTextInput"] input { color:#17233b !important; background:#ffffff !important; }
[data-testid="stChatInput"] textarea::placeholder, [data-testid="stTextInput"] input::placeholder { color:#64748b !important; opacity:1 !important; }
[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li, [data-testid="stMarkdownContainer"] td, [data-testid="stMarkdownContainer"] th { color:#17233b; }
[data-testid="stStatusWidget"] { color:#17233b !important; }
.small-muted { color:#52647d; font-size:.84rem; }
.metric-card { background:white; color:#17233b; border:1px solid #e6ebf2; padding:1rem; border-radius:14px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

init_memory()

with st.sidebar:
    st.markdown("## ✈️ TravelMate AI")
    st.caption("Your intelligent travel planning agent")
    if st.button("＋ New Chat", use_container_width=True, type="primary"):
        clear_memory()
        st.session_state.activity = []
        st.session_state.map_places = []
        st.rerun()

    st.divider()
    st.markdown("### API connections")
    groq_key = st.text_input("Groq API key", type="password", key="groq_key")
    tavily_key = st.text_input("Tavily API key", type="password", key="tavily_key")
    model = st.selectbox(
        "Groq model",
        ["groq/openai/gpt-oss-20b"],
        index=0,
        help="Groq's free-tier GPT-OSS 20B model, used by CrewAI through LiteLLM. Free-tier rate limits apply."
    )
    if st.button("Connect & Validate APIs", use_container_width=True):
        st.session_state.api_status = {"Groq": "Not tested", "Tavily": "Not tested"}
        if not groq_key:
            st.session_state.api_status["Groq"] = "Missing API key"
        else:
            ok, msg = validate_groq(groq_key, "openai/gpt-oss-20b")
            st.session_state.api_status["Groq"] = "Connected" if ok else f"Error: {msg}"
        if not tavily_key:
            st.session_state.api_status["Tavily"] = "Missing API key"
        else:
            ok, msg = validate_tavily(tavily_key)
            st.session_state.api_status["Tavily"] = "Connected" if ok else f"Error: {msg}"
    status = st.session_state.get("api_status", {})
    for name in ("Groq", "Tavily"):
        value = status.get(name, "Not validated")
        st.write(("🟢 " if value == "Connected" else "⚪ ") + f"**{name}:** {value}")
    st.divider()
    st.markdown("### Memory")
    st.success("Short-Term Memory active")
    st.caption("Current chat only · cleared by New Chat")
    st.caption("Long-Term Memory: disabled")
    if st.button("Clear Current Chat", use_container_width=True):
        clear_memory()
        st.session_state.activity = []
        st.session_state.map_places = []
        st.rerun()

st.markdown("""
<div class="hero">
  <h1>Plan a journey worth remembering.</h1>
  <p>Ask about destinations, local experiences, weather, budgets, or a complete day-by-day itinerary.</p>
</div>
""", unsafe_allow_html=True)

if "activity" not in st.session_state:
    st.session_state.activity = []

history = get_history()
if not history:
    st.markdown("### Where would you like to go?")
    prompts = [
        "Plan a 3-day trip to Islamabad for 25,000 PKR. I like history and nature.",
        "What are the best places to visit in Chitral?",
        "Check the weather in Murree for the next few days.",
    ]
    cols = st.columns(3)
    for col, prompt in zip(cols, prompts):
        with col:
            if st.button(prompt, use_container_width=True):
                st.session_state.pending_prompt = prompt
                st.rerun()
else:
    for item in history:
        role = item["role"]
        avatar = "🙂" if role == "user" else "✈️"
        with st.chat_message(role, avatar=avatar):
            st.markdown(item["content"])

prompt = st.session_state.pop("pending_prompt", None)
typed = st.chat_input("Message TravelMate AI…")
if typed:
    prompt = typed

if prompt:
    if not groq_key:
        st.error("Add your Groq API key in the sidebar before sending a message.")
    else:
        add_message("user", prompt)
        activity = []
        with st.chat_message("assistant", avatar="✈️"):
            with st.status("TravelMate is planning your response…", expanded=True) as status_box:
                try:
                    response, events, map_places = run_travel_agent(
                        user_message=prompt,
                        history=memory_context(),
                        groq_api_key=groq_key,
                        tavily_api_key=tavily_key,
                        model=model,
                    )
                    activity = events
                    st.session_state.map_places = map_places
                    status_box.update(label="Travel plan ready", state="complete", expanded=False)
                except Exception as exc:
                    response = (
                        "I couldn't complete that request. Please check your Groq API key, "
                        "network connection, and the error details below.\n\n"
                        f"**Error:** `{type(exc).__name__}: {str(exc)[:500]}`"
                    )
                    activity = [{"event": "Request failed", "detail": str(exc)[:500]}]
                    status_box.update(label="Request failed", state="error", expanded=True)
            st.markdown(response)
        add_message("assistant", response)
        st.session_state.activity = activity
        st.rerun()

map_places = st.session_state.get("map_places", [])
if map_places:
    st.markdown("### Confirmed destination map")
    map_obj = folium.Map(location=[map_places[0]["lat"], map_places[0]["lon"]], zoom_start=11, control_scale=True)
    for place in map_places:
        folium.Marker(
            [place["lat"], place["lon"]],
            tooltip=place["name"],
            popup=f"{place['name']}, {place.get('country', '')}",
        ).add_to(map_obj)
    st_folium(map_obj, use_container_width=True, height=390, returned_objects=[])

with st.expander("Agent Activity / Tool Execution", expanded=False):
    events = st.session_state.get("activity", [])
    if not events:
        st.caption("No agent actions recorded in this chat yet.")
    for event in events:
        st.write(f"• **{event.get('event','Action')}** — {event.get('detail','')}")

st.divider()
st.caption("Travel information can change. Verify opening hours, local rules, transport, and prices before travelling.")
