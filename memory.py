import streamlit as st


def init_memory():
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "conversation_id" not in st.session_state:
        st.session_state.conversation_id = 1


def add_message(role: str, content: str):
    init_memory()
    st.session_state.messages.append({"role": role, "content": str(content)})


def get_history():
    init_memory()
    return list(st.session_state.messages)


def memory_context(max_messages: int = 16) -> str:
    """Return bounded current-chat history for the next CrewAI turn."""
    messages = get_history()[-max_messages:]
    return "\n".join(
        f"{'User' if m['role'] == 'user' else 'TravelMate AI'}: {m['content'][:2500]}"
        for m in messages
    )


def clear_memory():
    st.session_state.messages = []
    st.session_state.conversation_id = st.session_state.get("conversation_id", 0) + 1
    st.session_state.activity = []
