import os, datetime as dt
from dotenv import load_dotenv
from fastapi.responses import JSONResponse
from fastapi import status

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from .models import IngestRequest, UpdateRequest, QueryRequest, QueryResult
from .store import md5, load_hashes, save_hashes

# Provider switch
PROVIDER   = os.getenv("PROVIDER", "ollama").lower()
CHROMA_DIR = os.getenv("CHROMA_DIR", "./.chroma")
COLLECTION = os.getenv("COLLECTION", "regulations")

def _make_embeddings():
    if PROVIDER == "ollama":
        from langchain_community.embeddings import OllamaEmbeddings
        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        model = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
        return OllamaEmbeddings(base_url=base, model=model)
    else:
        from langchain_openai import OpenAIEmbeddings
        api_key = os.getenv("OPENAI_API_KEY", "")
        model   = os.getenv("EMBED_MODEL", "text-embedding-3-small")
        return OpenAIEmbeddings(model=model, api_key=api_key)

def _make_llm():
    provider = os.getenv("PROVIDER", "ollama").lower()
    if provider == "ollama":
        from langchain_community.llms import Ollama
        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        model = os.getenv("OLLAMA_LLM_MODEL", "llama3.1")
        return Ollama(base_url=base, model=model)
    else:
        from langchain_openai import ChatOpenAI
        model = os.getenv("OPENAI_LLM_MODEL", "gpt-4o-mini")
        api_key = os.getenv("OPENAI_API_KEY", "")
        return ChatOpenAI(model=model, api_key=api_key, temperature=0)

# Vector DB (LangChain wrapper)
from langchain_chroma import Chroma
emb = _make_embeddings()
vdb = Chroma(collection_name=COLLECTION, embedding_function=emb, persist_directory=CHROMA_DIR)

# LangChain prompt & parser for RAG
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

llm = _make_llm()
QA_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are a precise assistant. Use ONLY the provided context. "
     "If multiple snippets conflict, choose the statement from the snippet with the most recent 'updated_at'. "
     "If nothing in context answers the question, say you don't know."),
    ("human",
     "Question: {question}\n\n"
     "Context (each block includes id and updated_at):\n{context}\n\n"
     "Give a concise answer and, if a numeric or factual value is asked, output just that value when possible.")
])

def _format_docs(docs):
    lines = []
    for d in docs:
        meta = d.metadata or {}
        uid = meta.get("id", "unknown")
        ts = meta.get("updated_at", "unknown")
        lines.append(f"[id={uid} updated_at={ts}]\n{d.page_content}")
    return "\n\n---\n\n".join(lines)

app = FastAPI(title="Dynamic Embeddings API (native, LangChain)", version="1.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"]
)

@app.get("/health")
def health():
    return {
        "ok": True,
        "provider": PROVIDER,
        "collection": COLLECTION,
        "embedding_model": os.getenv("OLLAMA_EMBED_MODEL") if PROVIDER=="ollama" else os.getenv("EMBED_MODEL"),
        "llm_provider": os.getenv("PROVIDER", "ollama"),
        "llm_model": os.getenv("OLLAMA_LLM_MODEL") if PROVIDER=="ollama" else os.getenv("OPENAI_LLM_MODEL"),
    }

@app.post("/ingest")
def ingest(req: IngestRequest):
    try:
        hashes = load_hashes()
        added, skipped = [], []
        now = dt.datetime.utcnow().isoformat() + "Z"
        for d in req.docs:
            if d.id not in hashes:
                meta = d.metadata or {}
                meta.setdefault("id", d.id)
                meta.setdefault("updated_at", now)
                vdb.add_texts(texts=[d.text], metadatas=[meta], ids=[d.id])
                hashes[d.id] = md5(d.text)
                added.append(d.id)
            else:
                skipped.append(d.id)
        save_hashes(hashes); 
        return {"ok": True, "added": added, "skipped": skipped, "total": len(hashes)}
    except Exception as e:
        return JSONResponse(
            {"ok": False, "error": str(e)},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@app.post("/update")
def update(req: UpdateRequest):
    try:
        hashes = load_hashes()
        created, reembedded, unchanged = [], [], []
        now = dt.datetime.utcnow().isoformat() + "Z"
        for d in req.docs:
            new_h = md5(d.text)
            old_h = hashes.get(d.id)
            meta = d.metadata or {}
            meta.setdefault("id", d.id)
            meta["updated_at"] = now
            if old_h is None:
                vdb.add_texts(texts=[d.text], metadatas=[meta], ids=[d.id])
                hashes[d.id] = new_h; created.append(d.id)
            elif old_h != new_h:
                vdb.delete(ids=[d.id])
                vdb.add_texts(texts=[d.text], metadatas=[meta], ids=[d.id])
                hashes[d.id] = new_h; reembedded.append(d.id)
            else:
                unchanged.append(d.id)
        save_hashes(hashes); 
        return {"ok": True, "created": created, "reembedded": reembedded, "unchanged": unchanged, "total": len(hashes)}
    except Exception as e:
        return JSONResponse(
            {"ok": False, "error": str(e)},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@app.post("/query", response_model=List[QueryResult])
def query(req: QueryRequest):
    try:
        # Only include filter if provided
        kwargs = {"k": req.k}
        if req.where:
            kwargs["filter"] = req.where
        results = vdb.similarity_search_with_relevance_scores(req.query, **kwargs)

        out = []
        for doc, score in results:
            out.append(QueryResult(
                id=doc.metadata.get("id",""),
                text=doc.page_content,
                score=float(score),
                metadata=doc.metadata
            ))
        return out
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.post("/ask")
def ask(req: QueryRequest):
    try:
        # Build kwargs and only add 'filter' when provided
        search_kwargs = {"k": req.k}
        if req.where:
            search_kwargs["filter"] = req.where

        retriever = vdb.as_retriever(search_kwargs=search_kwargs)
        docs = retriever.get_relevant_documents(req.query)

        context = _format_docs(docs)
        chain = QA_PROMPT | llm | StrOutputParser()
        answer = chain.invoke({"question": req.query, "context": context})

        sources = []
        for d in docs:
            meta = d.metadata or {}
            src_id = meta.get("id", "")
            updated = meta.get("updated_at")
            snippet = d.page_content[:300] + ("..." if len(d.page_content) > 300 else "")
            sources.append({"id": src_id, "updated_at": updated, "snippet": snippet})

        return {"ok": True, "answer": answer, "sources": sources}
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

@app.get("/stats")
def stats():
    hashes = load_hashes()
    return {"count": len(hashes), "ids": list(hashes.keys())}

@app.post("/warmup")
def warmup():
    """Force-load embedding model and LLM once to avoid first-call timeouts."""
    try:
        # tiny ingest/update cycle to load embeddings
        vdb.add_texts(texts=["warmup"], metadatas=[{"id": "warmup", "updated_at": dt.datetime.utcnow().isoformat()+"Z"}], ids=["__warmup__"])
        vdb.delete(ids=["__warmup__"])
        # run a tiny LLM call too (no context)
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        prompt = ChatPromptTemplate.from_messages([("human","say 'ready'")])
        out = (prompt | llm | StrOutputParser()).invoke({})
        return {"ok": True, "llm": out[:50]}
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

