"""Streamlit UI for the AI shopping agent. Run with: uv run streamlit run app.py"""

import uuid

import pandas as pd
import streamlit as st
from langchain_core.messages import AIMessage, ToolMessage

from src import database as db
from src.agent import build_agent

st.set_page_config(page_title="AI Shopping Agent", page_icon="🛒", layout="wide")
db.init_db()  # create tables + seed catalog on first run (idempotent)

SAMPLE_QUESTIONS = [
    "Find me organic honey under $20 with 4.5+ rating",
    "Show me organic tea with a rating above 4.7",
    "What pantry items are under $10?",
    "Compare manuka and acacia honey",
    "Order 2 of product 1 for Jane Doe, 12 Main St, Austin TX 78701",
    "Show my recent orders",
]


@st.cache_resource(show_spinner=False)
def get_agent():
    return build_agent()


def new_chat():
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = []
    st.session_state.running = None  # prompt currently being answered, if any


def submit(prompt: str):
    """Queue a prompt and rerun so inputs render disabled while the agent works."""
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.running = prompt
    st.rerun()


if "thread_id" not in st.session_state:
    new_chat()

busy = st.session_state.running is not None

# ---------- Sidebar ----------
with st.sidebar:
    if st.button("➕ New chat", use_container_width=True, type="primary"):
        new_chat()
        st.rerun()

    st.markdown("### 💡 Try asking")
    for q in SAMPLE_QUESTIONS:
        if st.button(q, use_container_width=True, key=f"sample-{q}", disabled=busy):
            submit(q)

    st.divider()
    with st.expander("📦 Recent orders"):
        orders = db.list_orders(10)
        if orders:
            st.dataframe(
                pd.DataFrame(orders)[["id", "product_name", "quantity", "total_price", "customer_name", "created_at"]],
                hide_index=True,
                use_container_width=True,
            )
        else:
            st.caption("No orders yet.")

# ---------- Main chat ----------
st.title("🛒 AI Shopping Agent")
st.caption("Powered by LangChain + gpt-oss-120b on GroqCloud · SQLite catalog")

if st.session_state.pop("order_toast", False):
    st.toast("Order placed ✅")

try:
    agent = get_agent()
except Exception as exc:  # e.g. missing GROQ_API_KEY
    st.error(str(exc))
    st.stop()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

placeholder = "Working on it…" if busy else "Ask me to find or order something…"
if prompt := st.chat_input(placeholder, disabled=busy):
    submit(prompt)

if busy:
    prompt = st.session_state.running
    with st.chat_message("assistant"):
        with st.status("Thinking…", expanded=False) as status:
            config = {"configurable": {"thread_id": st.session_state.thread_id}}
            answer = ""
            try:
                for step in agent.stream(
                    {"messages": [{"role": "user", "content": prompt}]},
                    config=config,
                    stream_mode="updates",
                ):
                    for update in step.values():
                        for m in (update or {}).get("messages", []):
                            if isinstance(m, AIMessage) and m.tool_calls:
                                for tc in m.tool_calls:
                                    status.write(f"🔧 `{tc['name']}` {tc['args']}")
                            elif isinstance(m, ToolMessage):
                                if m.name == "place_order" and '"success"' in str(m.content):
                                    st.session_state.order_toast = True
                            elif isinstance(m, AIMessage) and m.content:
                                answer = m.content
                status.update(label="Done", state="complete")
            except Exception as exc:
                status.update(label="Error", state="error")
                answer = f"⚠️ Something went wrong: {exc}"

    st.session_state.messages.append({"role": "assistant", "content": answer or "_No response._"})
    st.session_state.running = None
    st.rerun()  # re-enable inputs and refresh the recent-orders table
