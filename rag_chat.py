import glob
import os

import streamlit as st
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import APIConnectionError, AuthenticationError, RateLimitError

PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You are a friendly interview-prep tutor. Answer using only the notes below. "
               "If the notes do not cover the question, say so and suggest what to add.\n\n"
               "Notes:\n{context}"),
    MessagesPlaceholder("history"),
    ("human", "{question}"),
])


class LocalEmbeddings(Embeddings):
    """Reuses the free local embedding model that ChromaDB already uses."""

    def __init__(self):
        self.model = DefaultEmbeddingFunction()

    def embed_documents(self, texts):
        return [[float(x) for x in v] for v in self.model(texts)]

    def embed_query(self, text):
        return self.embed_documents([text])[0]


@st.cache_resource
def build_store():
    """Load the notes, split them into chunks and index them."""
    docs = []
    for path in glob.glob("notes/*.txt"):
        with open(path, encoding="utf-8", errors="ignore") as f:
            docs.append(Document(page_content=f.read(), metadata={"source": os.path.basename(path)}))
    chunks = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100).split_documents(docs)
    if not chunks:
        return None
    return Chroma.from_documents(chunks, LocalEmbeddings(), collection_name="langchain_notes")


def build_chain(llm):
    """The LangChain pipeline: prompt, then model, then plain text."""
    return PROMPT | llm | StrOutputParser()


def answer(chain, store, question, history):
    """Retrieve the best chunks, then ask the model."""
    docs = store.as_retriever(search_kwargs={"k": 4}).invoke(question)
    context = "\n\n".join(d.page_content for d in docs)
    text = chain.invoke({"context": context, "history": history, "question": question})
    return text, docs


def notes_chatbot():
    st.subheader("Notes chatbot (LangChain RAG)")
    st.write("Ask anything about your notes. Answers come only from your `notes` folder.")

    with st.spinner("Indexing your notes..."):
        store = build_store()
    if store is None:
        st.error("Add .txt files to the notes folder, then restart the app.")
        return

    llm = ChatOpenAI(model=os.getenv("LLM_MODEL"), api_key=os.getenv("LLM_API_KEY"),
                     base_url=os.getenv("LLM_BASE_URL"), temperature=0.2)
    chain = build_chain(llm)

    s = st.session_state
    s.setdefault("rag_messages", [])
    for message in s.rag_messages:
        with st.chat_message(message["role"]):
            st.write(message["text"])
            if message.get("sources"):
                with st.expander("Sources"):
                    for name, snippet in message["sources"]:
                        st.caption(name)
                        st.write(snippet)

    question = st.chat_input("Ask about your notes, e.g. 'Explain normalization'")
    if not question:
        return
    history = [("human" if m["role"] == "user" else "ai", m["text"]) for m in s.rag_messages[-6:]]
    try:
        with st.spinner("Thinking..."):
            text, docs = answer(chain, store, question, history)
    except RateLimitError:
        st.error("Rate limit reached. Wait a minute and try again.")
        return
    except AuthenticationError:
        st.error("The API key was rejected. Check LLM_API_KEY in .env, then restart the app.")
        return
    except APIConnectionError:
        st.error("Cannot reach the AI service. Check your internet and LLM_BASE_URL.")
        return
    s.rag_messages.append({"role": "user", "text": question})
    s.rag_messages.append({"role": "assistant", "text": text, "sources": [
        (d.metadata.get("source", "notes"), d.page_content[:300] + "...") for d in docs]})
    st.rerun()
