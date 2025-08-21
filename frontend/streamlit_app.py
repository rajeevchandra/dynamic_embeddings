import os, json, requests, streamlit as st

API_BASE = os.getenv("API_BASE", "http://localhost:8000")

st.set_page_config(page_title="Dynamic Embeddings (native)", layout="wide")
st.title("🔄 Dynamic Embeddings — Native Python (LangChain)")

tabs = st.tabs(["📥 Ingest", "✏️ Update", "🔎 Query", "🧠 Ask (RAG)", "📊 Stats"])

with tabs[0]:
    st.subheader("Ingest")
    sample = [{"id":"reg1","text":"All banks must maintain capital reserves of 10%."}]
    docs_json = st.text_area("Docs JSON", json.dumps(sample, indent=2), height=200)
    if st.button("Ingest"):
        try:
            r = requests.post(f"{API_BASE}/ingest", json={"docs": json.loads(docs_json)})
            st.code(r.json())
        except Exception as e:
            st.error(str(e))

with tabs[1]:
    st.subheader("Update")
    sample = [{"id":"reg1","text":"All banks must maintain capital reserves of 12%."}]
    upd_json = st.text_area("Update JSON", json.dumps(sample, indent=2), height=200)
    if st.button("Apply Update"):
        try:
            r = requests.post(f"{API_BASE}/update", json={"docs": json.loads(upd_json)})
            st.code(r.json())
        except Exception as e:
            st.error(str(e))

with tabs[2]:
    st.subheader("Query (similarity search)")
    q = st.text_input("Question", "What is the required capital reserve?")
    k = st.slider("Top K", 1, 10, 3)
    if st.button("Search"):
        try:
            r = requests.post(f"{API_BASE}/query", json={"query": q, "k": k})
            results = r.json()
            for row in results:
                header = f"ID: {row['id']}  •  Score: {row['score']:.4f}  •  updated: {row.get('metadata',{}).get('updated_at','?')}"
                with st.expander(header, expanded=False):
                    st.code(row["text"])
                    st.caption(row.get("metadata"))
        except Exception as e:
            st.error(str(e))


with tabs[3]:
    st.subheader("Ask a question (RAG)")
    q = st.text_input("Your question", "What is the required capital reserve?", key="ragq")
    k = st.slider("Top K (retrieval)", 1, 10, 4, key="ragk")
    show_chunks = st.checkbox("Show sources & retrieved chunks", value=True)
    if st.button("Ask"):
        try:
            # 1) RAG answer
            resp = requests.post(f"{API_BASE}/ask", json={"query": q, "k": k})
            try:
                data = resp.json()
            except ValueError:
                st.error(f"Backend returned non-JSON ({resp.status_code}).")
                st.code(resp.text[:500])
                st.stop()

            if not data.get("ok", True):
                st.error(f"/ask error: {data.get('error')}")
                st.stop()

            st.markdown("### Answer")
            st.write(data.get("answer", ""))

            st.markdown("### Sources")
            for s in data.get("sources", []):
                with st.expander(f"Source: {s.get('id','')}  •  updated: {s.get('updated_at','?')}"):
                    st.code(s.get("snippet",""))

            # 2) Optional: also show the exact retrieved chunks (vector results)
            if show_chunks:
                st.markdown("### Retrieved Chunks (vector search)")
                r2 = requests.post(f"{API_BASE}/query", json={"query": q, "k": k})
                results = r2.json()
                for row in results:
                    with st.expander(f"ID: {row['id']}  •  Score: {row['score']:.4f}  •  updated: {row.get('metadata',{}).get('updated_at','?')}"):
                        st.code(row["text"])
                        st.caption(row.get("metadata"))
        except Exception as e:
            st.error(str(e))


with tabs[4]:
    st.subheader("Stats")
    col1, col2 = st.columns(2)
    if col1.button("Refresh"):
        try:
            st.code(requests.get(f"{API_BASE}/stats").json())
        except Exception as e:
            st.error(str(e))
    auto = col2.toggle("Auto-refresh", value=False)
    if auto:
        import time
        ph = st.empty()
        try:
            while True:
                ph.code(requests.get(f"{API_BASE}/stats").json())
                time.sleep(5)
        except Exception as e:
            st.error(str(e))
