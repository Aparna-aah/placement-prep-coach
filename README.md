[README.md](https://github.com/user-attachments/files/36695372/README.md)
# Placement Prep Coach

An AI interview coach for freshers. Upload your resume and a job description, and the app picks topics to prepare, asks questions from your own study notes, grades your answers, finds the gaps in your resume and helps you fix them.

**[Live demo](YOUR_LIVE_LINK)** | Built with Python, Streamlit, ChromaDB, LangChain and the Gemini API

![Practice mode](screenshots/practice.png)

## Features

- **Practice mode:** questions are chosen for the job, based on your resume and the role. Each answer gets a score out of 10, feedback, a model answer and the notes the question came from.
- **Voice answers:** speak your answer, and it is turned into text you can edit before submitting.
- **Skill gap report:** compares your resume with a job description and lists what is missing, why it matters and how to learn it.
- **Mock interview:** 10 timed questions (2 minutes each) with a final score, strengths and weaknesses.
- **Resume companion:** asks about each gap, then rewrites your resume using only facts you confirm. It never invents skills, and lists anything you lack as a project to build. Download the result as a Word file.
- **Notes chatbot:** a LangChain RAG chatbot that answers only from your notes and shows its sources.
- **History and revision plan:** saves every graded answer, charts your weak topics and builds a 7-day revision plan.

![Skill gap report](screenshots/skill-gap.png)
![Mock interview](screenshots/mock-interview.png)
![Resume companion](screenshots/resume-companion.png)

## How it works

```
Resume + Job description
        |
   Analyser agent ---- picks topics to prepare
        |
   Retriever --------- finds matching chunks in your notes (ChromaDB)
        |
   Interviewer agent - writes a question from those chunks
        |
   Grader agent ------ scores your answer and explains why
        |
   Planner ----------- picks the next topic (weakest first)
```

The notes in the `notes/` folder are split into chunks, embedded with a local embedding model and stored in ChromaDB. Questions and answers are grounded in those chunks (retrieval-augmented generation), so the coach stays on topic instead of guessing.

## Tech stack

| Part | Tool |
|---|---|
| Language | Python |
| Interface | Streamlit |
| Vector database | ChromaDB |
| RAG framework | LangChain |
| Language model | Gemini API (through the OpenAI-compatible endpoint) |
| Saved history | SQLite |
| Resume export | python-docx |

## Project structure

```
app.py          main app, layout and the practice flow
features.py     skill gap report, mock interview and voice answers
companion.py    resume companion
rag_chat.py     LangChain notes chatbot
extras.py       saved history and revision plan
notes/          your study notes (.txt files)
```

## Run it locally

1. Clone the project:
   ```
   git clone https://github.com/Aparna-aah/placement-prep-coach.git
   cd placement-prep-coach
   ```
2. Create and activate a virtual environment (Python 3.12 recommended):
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
3. Install the packages:
   ```
   pip install -r requirements.txt
   ```
4. Get a Gemini API key from Google AI Studio, then create a file named `.env`:
   ```
   LLM_API_KEY=your_key
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_MODEL=your_model_name
   ```
5. Add your study notes as `.txt` files in the `notes/` folder.
6. Start the app:
   ```
   streamlit run app.py
   ```

Never commit your `.env` file. It is already listed in `.gitignore`.

## Deployment

The app is deployed on Streamlit Community Cloud. The three values above are stored in the app's **Secrets** settings instead of a `.env` file.

## Limitations and next steps

- Answers are graded by a language model, so scores are a guide and not an exam result.
- Question quality depends on the notes you provide.
- Saved history may reset on the free cloud tier, because its storage is temporary.
- Planned: a LangGraph workflow for the agents, automated tests for the grading prompts and a larger notes library.
