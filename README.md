# Dynamic Embeddings (Native Windows) — LangChain + Ollama + RAG

Local-only, no Docker. Real-time dynamic embeddings pipeline:
- **Folder watcher** → auto `/ingest` or `/update` when files change
- **FastAPI backend** using **LangChain** (Chroma vector store)
- **Provider switch**: **Ollama** by default, **OpenAI** as drop‑in placeholder
- **Streamlit UI** with **Ask (RAG)** tab and sources
- Windows `.bat` scripts for 1‑click dev

## 1) Prereqs
- Python 3.11+ on Windows
- (Optional) [Ollama for Windows](https://ollama.com/download)

## 2) First-time setup
Open `cmd.exe` in this folder and run:
```
setup_venv.bat
```
This creates a virtualenv, installs requirements, and copies `.env.example` → `.env`.

## 3) Pull Ollama models (optional, if using PROVIDER=ollama)
Open another terminal and run:
```
ollama pull nomic-embed-text
ollama pull llama3.1
```
Ollama listens at `http://localhost:11434` by default.

## 4) Run everything
Double‑click:
```
run_all.bat
```
This opens three windows:
- API (FastAPI): http://localhost:8000/health
- UI (Streamlit): http://localhost:8501
- WATCHER logs

## 5) Test the pipeline
- Add a `.txt/.md/.json` file to `watched_docs\`. New files call **/ingest**.
- Edit an existing file. Changes call **/update** and **only re-embed changed IDs**.
- In the UI:
  - **Ingest** or **Update** with the provided JSON
  - **Query** to see raw similar documents
  - **Ask (RAG)** to get an LLM answer grounded in retrieved docs + sources

## 6) Switch to OpenAI (placeholder)
Edit `.env`:
```
PROVIDER=openai
OPENAI_API_KEY=sk-...
EMBED_MODEL=text-embedding-3-small
OPENAI_LLM_MODEL=gpt-4o-mini
```
Re-run `run_api.bat` (or `run_all.bat`).

## 7) Stop processes
Run:
```
stop_all.bat
```

## Notes
- All embeddings & vectors are handled via **LangChain**:
  - `OllamaEmbeddings` / `OpenAIEmbeddings`
  - `Chroma` vector store (`langchain-chroma`)
- RAG endpoint `/ask` uses a **LangChain prompt** and LLM (Ollama or OpenAI) with citations.
- You can customize the UI in `frontend\streamlit_app.py`.
