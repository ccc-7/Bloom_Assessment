import streamlit as st

st.set_page_config(
    page_title="Bloom Assessment",
    layout="centered",
)

st.title("Bloom Assessment")
st.caption("English assessment questions and answer feedback")
st.info(
    "Input prototype: classification and answer analysis "
    "have not been connected yet."
)

with st.form("assessment_form"):
    course_context = st.text_input(
        "Course context (optional)",
        placeholder="e.g. Computer Networks",
    )

    question = st.text_area(
        "Assessment question",
        height=140,
        placeholder="Enter one English assessment question.",
    )

    answer = st.text_area(
        "Answer (optional)",
        height=180,
        placeholder="Enter an answer if you want to analyse it.",
    )

    submitted = st.form_submit_button("Submit")

if submitted:
    if not question.strip():
        st.warning("Please enter an assessment question.")
    else:
        st.success("Input received.")
        st.subheader("Submitted content")

        st.json({
            "course_context": course_context.strip(),
            "question": question.strip(),
            "answer": answer.strip(),
        })