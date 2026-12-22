import glob
import json
import os

import chromadb
import streamlit as st
from dotenv import load_dotenv
from openai import APIConnectionError, AuthenticationError, OpenAI, RateLimitError

import companion
import extras
import features
import rag_chat

st.set_page_config(page_title="Placement Prep Coach", page_icon="🎯", layout="wide")
load_dotenv()
llm = OpenAI(api_key=os.getenv("LLM_API_KEY"), base_url=os.getenv("LLM_BASE_URL"))

STYLES = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');

.stApp { background: linear-gradient(160deg, #0B1220 0%, #101B30 55%, #0B1220 100%); }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] { background: #0E1728; border-right: 1px solid #243352; }
.block-container { max-width: 960px; }
h1, h2, h3, p, label, button, textarea { font-family: 'Inter', sans-serif !important; }
h1 { border-bottom: 3px solid #4F8CFF; padding-bottom: 14px !important; }
[class*="st-key-card"] {
    background: #152033;
    border: 1px solid #2A3B5F !important;
    border-radius: 12px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, .35);
    animation: appear .4s ease-out;
}

/* Light text everywhere */
.stApp, .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label,
.stApp li, .stApp span, .stApp small, [data-testid="stMetricValue"],
[data-testid="stCaptionContainer"] {
    color: #F1F5FB !important;
}

/* Input boxes */
.stApp textarea, .stApp input {
    background: #1B2942 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF;
}
.stApp textarea::placeholder { color: #9FB0CC !important; -webkit-text-fill-color: #9FB0CC; }
[data-testid="stFileUploaderDropzone"],
[data-testid="stFileUploaderFile"] { background: #1B2942 !important; }

/* Buttons */
.stApp button {
    background: #2563EB !important;
    border: 1px solid #60A5FA !important;
    border-radius: 8px;
    font-weight: 600;
    transition: transform .2s;
}
.stApp button * { color: #FFFFFF !important; }
.stApp button:hover { transform: translateY(-2px); }

@keyframes appear { from { opacity: 0; transform: translateY(10px); } }
@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }
</style>
"""


def ask(prompt):
    """Send a prompt to the model and return its JSON reply as a dict."""
    try:
        reply = llm.chat.completions.create(
            model=os.getenv("LLM_MODEL"),
            messages=[{"role": "user", "content": prompt + "\nReply with JSON only."}],
        ).choices[0].message.content
        return json.loads(reply[reply.find("{"): reply.rfind("}") + 1])
    except RateLimitError:
        st.error("Rate limit reached. Wait a minute and try again.")
    except AuthenticationError:
        st.error("The API key was rejected. Check LLM_API_KEY in .env, then restart the app.")
    except APIConnectionError:
        st.error("Cannot reach the AI service. Check your internet and LLM_BASE_URL.")
    except ValueError:
        st.error("The AI sent an unreadable reply. Please try again.")
    st.stop()


@st.cache_resource
def load_notes():
    """RAG step 1: cut notes into chunks and store them."""
    store = chromadb.Client().get_or_create_collection("notes")
    for path in glob.glob("notes/*.txt"):
        with open(path, encoding="utf-8", errors="ignore") as f:
            words = f.read().split()
        for i in range(0, len(words), 300):
            store.upsert(ids=[f"{path}-{i}"], documents=[" ".join(words[i:i + 300])])
    return store


def analyse(resume, job):
    """Analyser agent: find what to prepare."""
    return ask(f"Resume:\n{resume}\n\nJob:\n{job}\n\n"
               'List up to 5 topics to prepare, as {"topics": ["..."]}')["topics"]


def make_question(topic):
    """Retriever and interviewer agents."""
    found = load_notes().query(query_texts=[topic], n_results=3)
    context = "\n".join(found["documents"][0])
    question = ask(f"Using only these notes:\n{context}\n\nAsk one interview question "
                   f'on {topic}, as {{"question": "..."}}')["question"]
    return question, context


def grade(question, answer, context):
    """Grader agent."""
    return ask(f"Notes:\n{context}\n\nQuestion: {question}\nAnswer: {answer}\n\n"
               'Grade it as {"score": 0 to 10, "feedback": "...", '
               '"model_answer": "a strong short answer"}')


def next_topic():
    """Planner agent: untried topics first, then the weakest one."""
    s = st.session_state
    return min(s.topics, key=lambda t: s.scores.get(t, -1))


def new_question():
    s = st.session_state
    s.topic = next_topic()
    s.question, s.context = make_question(s.topic)


s = st.session_state
st.markdown(STYLES, unsafe_allow_html=True)

with st.sidebar:
    st.header("Your details")
    mode = st.radio("Mode", ["Practice", "Skill gap report", "Mock interview",
                             "Resume companion", "Notes chatbot (LangChain)",
                             "History and revision plan"])
    resume_file = st.file_uploader("Your resume (PDF)", type="pdf")
    job = st.text_area("Job description", height=250)
    start = mode == "Practice" and st.button(
        "Start practice", type="primary", use_container_width=True)

st.title("Placement Prep Coach")

if mode == "Skill gap report":
    features.gap_report(ask, resume_file, job)
    st.stop()

if mode == "Mock interview":
    features.mock_interview(llm, ask, analyse, load_notes, resume_file, job)
    st.stop()

if mode == "Resume companion":
    companion.resume_companion(ask, resume_file, job)
    st.stop()

if mode == "Notes chatbot (LangChain)":
    rag_chat.notes_chatbot()
    st.stop()

if mode == "History and revision plan":
    extras.history_page(ask)
    st.stop()

if start:
    if not (resume_file and job):
        st.warning("Add both your resume and a job description.")
    elif load_notes().count() == 0:
        st.error("Add .txt files to the notes folder, then restart the app.")
    else:
        with st.spinner("Preparing your first question..."):
            resume = features.read_resume(resume_file)
            s.topics, s.scores, s.result, s.number = analyse(resume, job), {}, None, 1
            new_question()

if "question" not in s:
    st.write("Practise interview questions matched to your resume and target role.")
    steps = [("Upload", "Add your resume and a job description."),
             ("Practise", "Answer questions picked for that role."),
             ("Improve", "Get a score, feedback and your weak areas.")]
    for i, (col, (title, text)) in enumerate(zip(st.columns(3), steps)):
        with col.container(border=True, key=f"card_step{i}"):
            st.subheader(title)
            st.write(text)
    st.stop()

with st.container(border=True, key=f"card_{s.number}"):
    st.caption(f"Question {s.number}, on {s.topic}")
    st.subheader(s.question)

answer = features.answer_box(llm, f"answer_{s.number}")
if st.button("Check my answer", type="primary") and answer:
    with st.spinner("Checking..."):
        s.result = grade(s.question, answer, s.context)
        s.scores[s.topic] = s.result["score"]
        extras.save_attempt(s.topic, s.question, answer, s.result["score"])

if s.result:
    with st.container(border=True, key="card_result"):
        st.metric("Score", f"{s.result['score']} / 10")
        st.write(s.result["feedback"])
    with st.expander("See a model answer"):
        st.write(s.result.get("model_answer", "No model answer was returned."))
    with st.expander("Notes this question came from"):
        st.write(s.context)
    if st.button("Next question"):
        s.result = None
        s.number += 1
        new_question()
        st.rerun()

if s.scores:
    st.subheader("Your progress")
    average = sum(float(x) for x in s.scores.values()) / len(s.scores)
    a, b = st.columns(2)
    a.metric("Average score", f"{average:.1f} / 10")
    b.metric("Topics tried", f"{len(s.scores)} / {len(s.topics)}")
    for topic, score in s.scores.items():
        st.progress(min(float(score) / 10, 1.0), text=f"{topic}: {score}/10")
