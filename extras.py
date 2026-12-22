import sqlite3
from contextlib import closing

import pandas as pd
import streamlit as st

DB = "prep.db"


def _connect():
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        time TEXT DEFAULT CURRENT_TIMESTAMP,
        topic TEXT, question TEXT, answer TEXT, score REAL)""")
    return conn


def save_attempt(topic, question, answer, score):
    """Save one graded answer so it survives restarts."""
    try:
        score = float(score)
    except (TypeError, ValueError):
        score = 0.0
    with closing(_connect()) as conn:
        conn.execute("INSERT INTO attempts (topic, question, answer, score) VALUES (?, ?, ?, ?)",
                     (topic, question, answer, score))
        conn.commit()


def load_history():
    with closing(_connect()) as conn:
        return pd.read_sql_query(
            "SELECT time, topic, question, answer, score FROM attempts ORDER BY id DESC", conn)


def history_page(ask):
    st.subheader("History and revision plan")
    df = load_history()
    if df.empty:
        st.info("No saved answers yet. Practise a few questions first.")
        return

    a, b = st.columns(2)
    a.metric("Answers saved", len(df))
    b.metric("Average score", f"{df['score'].mean():.1f} / 10")

    by_topic = df.groupby("topic")["score"].mean().sort_values()
    st.write("**Average score by topic** (weakest first)")
    st.bar_chart(by_topic)

    with st.expander("All saved answers"):
        st.dataframe(df, use_container_width=True)
    st.download_button("Download history (CSV)", df.to_csv(index=False),
                       file_name="prep_history.csv", mime="text/csv")

    if st.button("Make my 7-day revision plan"):
        with st.spinner("Planning..."):
            st.session_state.plan = ask(
                f"A student's average scores out of 10 by topic: {by_topic.round(1).to_dict()}.\n"
                "Make a 7-day revision plan that spends more time on the weakest topics. "
                'Reply as {"days": [{"day": "Day 1", "focus": "...", "tasks": ["..."]}]}')

    plan = st.session_state.get("plan")
    if plan:
        for d in plan["days"]:
            with st.expander(f"{d['day']}: {d['focus']}", expanded=d["day"] == "Day 1"):
                for task in d["tasks"]:
                    st.write(f"- {task}")
