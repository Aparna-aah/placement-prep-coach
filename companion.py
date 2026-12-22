import io
import json

import streamlit as st
from docx import Document

import features

RULES = ("Rules: use only facts from the original resume and the student's own answers. "
         "Never invent jobs, projects, tools, numbers or dates. Add a skill only if the "
         "student confirmed real experience with it. Improve the wording with strong action "
         "verbs and keywords from the job description. Keep it to one page. ")

SHAPE = ('{"reply": "short note on what you changed", "resume": {"name": "...", '
         '"contact": "...", "summary": "...", "skills": ["..."], '
         '"experience": [{"title": "...", "org": "...", "dates": "...", "bullets": ["..."]}], '
         '"projects": [{"name": "...", "bullets": ["..."]}], "education": ["..."], '
         '"certifications": ["..."]}, "not_claimed": [{"skill": "...", '
         '"suggestion": "a small honest project or course to gain it"}]}')


def show_resume(r):
    st.markdown(f"## {r.get('name', '')}")
    st.caption(r.get("contact", ""))
    if r.get("summary"):
        st.markdown("**Summary**")
        st.write(r["summary"])
    if r.get("skills"):
        st.markdown("**Skills**")
        st.write(", ".join(r["skills"]))
    for title, key in [("Experience", "experience"), ("Projects", "projects")]:
        if r.get(key):
            st.markdown(f"**{title}**")
            for item in r[key]:
                parts = [item.get("title") or item.get("name"), item.get("org"), item.get("dates")]
                st.write("**" + " | ".join(p for p in parts if p) + "**")
                for bullet in item.get("bullets", []):
                    st.write(f"- {bullet}")
    for title, key in [("Education", "education"), ("Certifications", "certifications")]:
        if r.get(key):
            st.markdown(f"**{title}**")
            for line in r[key]:
                st.write(f"- {line}")


def to_docx(r):
    doc = Document()
    doc.add_heading(r.get("name", "Resume"), 0)
    doc.add_paragraph(r.get("contact", ""))
    if r.get("summary"):
        doc.add_heading("Summary", 1)
        doc.add_paragraph(r["summary"])
    if r.get("skills"):
        doc.add_heading("Skills", 1)
        doc.add_paragraph(", ".join(r["skills"]))
    for title, key in [("Experience", "experience"), ("Projects", "projects")]:
        if r.get(key):
            doc.add_heading(title, 1)
            for item in r[key]:
                parts = [item.get("title") or item.get("name"), item.get("org"), item.get("dates")]
                doc.add_paragraph(" | ".join(p for p in parts if p)).runs[0].bold = True
                for bullet in item.get("bullets", []):
                    doc.add_paragraph(bullet, style="List Bullet")
    for title, key in [("Education", "education"), ("Certifications", "certifications")]:
        if r.get(key):
            doc.add_heading(title, 1)
            for line in r[key]:
                doc.add_paragraph(line, style="List Bullet")
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def resume_companion(ask, resume_file, job):
    s = st.session_state
    st.subheader("Resume companion")
    st.write("I find the gaps, ask you about each one, then rebuild your resume. "
             "I only use what is true, so I will never add skills you don't have.")
    if not (resume_file and job):
        st.info("Add your resume and a job description in the sidebar.")
        return

    resume_text = features.read_resume(resume_file)

    if "gaps" not in s and st.button("Step 1: find my gaps"):
        with st.spinner("Comparing..."):
            s.gaps = ask(f"Resume:\n{resume_text}\n\nJob:\n{job}\n\n"
                         "A skill is missing only if the resume does not show it. "
                         'Reply as {"matched": ["..."], "missing": '
                         '[{"skill": "...", "why": "...", "how": "..."}]}')
        st.rerun()
    if "gaps" not in s:
        return

    st.markdown("**Step 2: tell me what is true.** For each gap, describe real experience "
                "(project, course, where you used it). Leave it empty if you have none.")
    answers = {}
    for i, gap in enumerate(s.gaps["missing"]):
        answers[gap["skill"]] = st.text_input(f"{gap['skill']}: {gap['why']}", key=f"have_{i}")

    if st.button("Step 3: build my corrected resume", type="primary"):
        told = {k: v for k, v in answers.items() if v.strip()} or "The student gave no extra details."
        with st.spinner("Writing your resume..."):
            out = ask(f"{RULES}\nOriginal resume:\n{resume_text}\n\nJob:\n{job}\n\n"
                      f"Student's answers about the gaps:\n{told}\n\n"
                      f"Write the improved resume. Reply as {SHAPE}")
        s.comp = {"resume": out["resume"], "not_claimed": out.get("not_claimed", []),
                  "chat": [("assistant", out.get("reply", "Your resume is ready."))]}

    comp = s.get("comp")
    if not comp:
        return

    for role, text in comp["chat"]:
        with st.chat_message(role):
            st.write(text)

    with st.container(border=True, key="card_resume"):
        show_resume(comp["resume"])
    st.download_button("Download as Word (.docx)", to_docx(comp["resume"]),
                       file_name="corrected_resume.docx",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

    if comp["not_claimed"]:
        st.markdown("**Not added, because you have no experience yet. Build these to close the gap:**")
        for item in comp["not_claimed"]:
            st.write(f"- **{item['skill']}**: {item['suggestion']}")

    request = st.chat_input("Ask me to change something, e.g. 'make the summary shorter'")
    if request:
        comp["chat"].append(("user", request))
        with st.spinner("Updating..."):
            out = ask(f"{RULES}\nCurrent resume JSON:\n{json.dumps(comp['resume'])}\n\n"
                      f"Job:\n{job}\n\nStudent's request: {request}\n\n"
                      f"Apply it truthfully. Reply as {SHAPE}")
        comp["resume"] = out["resume"]
        comp["not_claimed"] = out.get("not_claimed", comp["not_claimed"])
        comp["chat"].append(("assistant", out.get("reply", "Done.")))
        st.rerun()
