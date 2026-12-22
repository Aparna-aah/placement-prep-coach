import base64
import os
import time

import streamlit as st
from pypdf import PdfReader

LIMIT = 120  # seconds per mock question


def read_resume(file):
    file.seek(0)
    return "\n".join(p.extract_text() or "" for p in PdfReader(file).pages)


def answer_box(llm, key):
    """Voice answers: record, turn speech into text, let the user edit it."""
    audio = st.audio_input("Speak your answer (or type below)", key=f"audio_{key}")
    if audio and st.session_state.get(f"heard_{key}") != audio.getvalue():
        with st.spinner("Listening..."):
            data = base64.b64encode(audio.getvalue()).decode()
            reply = llm.chat.completions.create(
                model=os.getenv("LLM_MODEL"),
                messages=[{"role": "user", "content": [
                    {"type": "text", "text": "Transcribe this audio. Return only the words."},
                    {"type": "input_audio", "input_audio": {"data": data, "format": "wav"}},
                ]}],
            )
        st.session_state[key] = reply.choices[0].message.content
        st.session_state[f"heard_{key}"] = audio.getvalue()
    return st.text_area("Your answer", height=150, key=key)


def gap_report(ask, resume_file, job):
    st.subheader("Skill gap report")
    if not (resume_file and job):
        st.info("Add your resume and a job description in the sidebar.")
        return
    if st.button("Find my gaps"):
        with st.spinner("Comparing..."):
            st.session_state.gaps = ask(
                f"Resume:\n{read_resume(resume_file)}\n\nJob:\n{job}\n\n"
                "Compare them. A skill is missing only if the resume does not show it. "
                'Reply as {"matched": ["..."], "missing": '
                '[{"skill": "...", "why": "...", "how": "..."}]}')
    gaps = st.session_state.get("gaps")
    if gaps:
        st.write("**You already show:** " + ", ".join(gaps["matched"]))
        st.write("**Missing from your resume:**")
        st.table(gaps["missing"])


@st.fragment(run_every=1)
def timer():
    left = LIMIT - int(time.time() - st.session_state.mock["began"])
    if left > 0:
        st.progress(left / LIMIT, text=f"Time left: {left} seconds")
    else:
        st.error("Time's up. Submit what you have.")


def mock_interview(llm, ask, analyse, load_notes, resume_file, job):
    s = st.session_state
    st.subheader("Mock interview: 10 questions, 2 minutes each")

    if st.button("Start new mock interview"):
        if not (resume_file and job):
            st.warning("Add your resume and a job description first.")
            return
        with st.spinner("Setting your paper..."):
            topics = analyse(read_resume(resume_file), job)
            found = load_notes().query(query_texts=topics, n_results=2)
            notes = "\n".join({d for docs in found["documents"] for d in docs})
            questions = ask(
                f"Topics: {topics}\nNotes:\n{notes}\n\nWrite 10 different interview "
                'questions on these topics, as {"questions": ["..."]}')["questions"][:10]
        # A new id gives each interview fresh answer boxes
        s.mock = {"id": int(time.time()), "questions": questions,
                  "answers": [], "began": time.time(), "report": None}

    m = s.get("mock")
    if not m:
        return

    n = len(m["answers"])
    if n < len(m["questions"]):
        st.write(f"**Question {n + 1} of {len(m['questions'])}:** {m['questions'][n]}")
        timer()
        answer = answer_box(llm, f"mock_{m['id']}_{n}")
        if st.button("Submit and continue"):
            m["answers"].append({"question": m["questions"][n], "answer": answer,
                                 "seconds": int(time.time() - m["began"])})
            m["began"] = time.time()
            st.rerun()
        return

    if not m["report"] and st.button("Get my final report"):
        with st.spinner("Marking..."):
            m["report"] = ask(
                f"Mark this interview. Time limit per answer is {LIMIT} seconds.\n"
                f"{m['answers']}\n\nReply as "
                '{"score": 0 to 100, "strengths": ["..."], "weaknesses": ["..."], '
                '"questions": [{"question": "...", "marks": 0 to 10, "tip": "..."}]}')
    report = m["report"]
    if report:
        st.metric("Final score", f"{report['score']} / 100")
        st.write("**Strengths:** " + "; ".join(report["strengths"]))
        st.write("**Work on:** " + "; ".join(report["weaknesses"]))
        st.table(report["questions"])

