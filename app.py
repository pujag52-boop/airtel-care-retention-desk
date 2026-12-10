# Part E — E4 Task 2: Airtel Care Console

import json
import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT))

from guards import guard
from rag import build_chunks, retrieve
from mock_llm import mock_answer, FALLBACK, REFUSAL


st.set_page_config(
    page_title="Airtel Care Console",
    page_icon="📞",
    layout="centered"
)

st.title("Airtel Care Console")
st.write("Ask questions about Airtel customer care services.")


@st.cache_resource
def load_care_resources():
    # Load the selected retrieval configuration and chunk store once.
    choice_path = PROJECT / "outputs" / "rag_choice.json"

    with open(choice_path, "r", encoding="utf-8") as file:
        config = json.load(file)

    chunks = build_chunks(strategy=config["strategy"])

    return config, chunks


config, chunks = load_care_resources()


def get_answer(question):
    # Retrieve using the selected E2 configuration.
    retrieved = retrieve(
        question,
        chunks,
        k=config["k"]
    )

    if not retrieved or retrieved[0]["similarity"] < config["threshold"]:
        return FALLBACK

    facts = "\n".join(item["chunk_text"] for item in retrieved)

    from rag import SYSTEM_PROMPT

    prompt = (
        SYSTEM_PROMPT
        + "\nFACTS:\n"
        + facts
        + "\nQUESTION: "
        + question
    )

    return mock_answer(prompt)


if "history" not in st.session_state:
    st.session_state.history = []


question = st.text_input(
    "Ask the care desk",
    key="question"
)

if st.button("Ask", key="ask"):
    decision = guard(question)

    if decision != "allow":
        message = f"Blocked: {decision}"
        st.warning(message)

        st.session_state.history.append({
            "question": question,
            "outcome": message
        })

    else:
        try:
            answer = get_answer(question)

            if answer in (FALLBACK, REFUSAL):
                st.error(answer)
                outcome = answer
            else:
                st.success(answer)
                outcome = answer

            st.session_state.history.append({
                "question": question,
                "outcome": outcome
            })

        except Exception as error:
            message = f"Care console error: {error}"
            st.error(message)

            st.session_state.history.append({
                "question": question,
                "outcome": message
            })


st.sidebar.title("Question History")

for index, item in enumerate(st.session_state.history, start=1):
    st.sidebar.markdown(f"**{index}. {item['question']}**")
    st.sidebar.markdown(item["outcome"])
    st.sidebar.divider()
