import os
import logging
import json
import re

logger = logging.getLogger("rag_service")

# Try to import chromadb and sentence_transformers
try:
    import chromadb
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_community.vectorstores import Chroma
    from langchain_core.documents import Document
    from langchain.retrievers.multi_query import MultiQueryRetriever
    from langchain_groq import ChatGroq
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

PERSIST_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vector_db")
COLLECTION_NAME = "agent_rag_collection"

# Memory-based fallback database if Chroma is not available
_FALLBACK_DOCS = []

def get_source_file_path():
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(backend_dir, "source_document.txt")

def populate_vector_db():
    """Reads source documents, chunks them, and adds them to Chroma or fallback memory db"""
    source_file = get_source_file_path()
    
    if not os.path.exists(source_file):
        with open(source_file, "w") as f:
            f.write(
                "Healthcare integrations must comply with HIPAA regulations. Data encryption at rest and in transit is mandatory. Multi-factor authentication is required for user portals. Healthcare project implementation typically includes security audit (week 1-2), system design (week 3), API integration (week 4-5), and compliance verification (week 6). Product Prodo-X Healthcare tier is priced at $499/month and includes automated medical coding features.\n\n"
                "Standard software development follow Agile practices. Core phases: backlog grooming, sprint planning (2-week sprints), code review with mandatory 2-approvals, automated QA checks, and blue-green deployment. Average software project budget is $50,000 for MVP.\n\n"
                "Standard business proposal pricing tiers: Basic: $199/month, Professional: $399/month, Enterprise: $999/month. Healthcare templates get a 10% discount for non-profit entities. Timeline is usually structured around milestones."
            )
            
    with open(source_file, "r") as f:
        text = f.read()

    # Split text into simple sentences/paragraphs for fallback search
    global _FALLBACK_DOCS
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    _FALLBACK_DOCS = []
    for para in paragraphs:
        _FALLBACK_DOCS.append(para)
        
    if CHROMA_AVAILABLE:
        try:
            from langchain_text_splitters import RecursiveCharacterTextSplitter
            splitter = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=50)
            chunks = splitter.split_text(text)
            split_docs = [Document(page_content=chunk) for chunk in chunks]
            
            client = chromadb.PersistentClient(path=PERSIST_DIR)
            try:
                client.delete_collection(COLLECTION_NAME)
            except Exception:
                pass
                
            global vectorstore, embeddings
            embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
            vectorstore = Chroma.from_documents(
                documents=split_docs,
                embedding=embeddings,
                persist_directory=PERSIST_DIR,
                collection_name=COLLECTION_NAME
            )
            try:
                vectorstore.persist()
            except Exception:
                pass
            logger.info("Chroma Vector DB populated successfully.")
        except Exception as e:
            logger.warning(f"Failed to populate Chroma vector DB, using pure-python fallback: {e}")
    else:
        logger.info("Chroma is not installed. Pure-python fallback database initialized.")

def query_vector_db(query: str, k: int = 2) -> str:
    """Retrieve matches. Uses MultiQueryRetriever if Chroma is available, else basic python string matcher"""
    source_file = get_source_file_path()
    if not _FALLBACK_DOCS and os.path.exists(source_file):
        populate_vector_db()
        
    if CHROMA_AVAILABLE:
        try:
            global vectorstore, embeddings
            if 'vectorstore' not in globals() or vectorstore is None:
                embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
                vectorstore = Chroma(
                    persist_directory=PERSIST_DIR,
                    embedding_function=embeddings,
                    collection_name=COLLECTION_NAME
                )
            
            api_key = os.getenv("GROQ_KEY") or os.getenv("GROQ_API_KEY") or ""
            llm = ChatGroq(
                api_key=api_key,
                model="llama-3.3-70b-versatile",
                temperature=0.0
            )
            retriever_from_llm = MultiQueryRetriever.from_llm(
                retriever=vectorstore.as_retriever(search_kwargs={"k": k}),
                llm=llm
            )
            results = retriever_from_llm.invoke(query)
            matched_docs = [doc.page_content for doc in results]
            
            seen = set()
            deduped = []
            for doc in matched_docs:
                if doc not in seen:
                    seen.add(doc)
                    deduped.append(doc)
            return "\n\n".join(deduped) if deduped else "No relevant background details found."
        except Exception as e:
            logger.warning(f"Chroma retriever failed, falling back to keyword search: {e}")
            
    # Pure-Python Keyword Matcher Fallback
    query_words = set(re.sub(r'[^\w\s]', '', query.lower()).split())
    if not query_words:
        return "\n\n".join(_FALLBACK_DOCS[:k]) if _FALLBACK_DOCS else "No relevant background details found."
        
    scored_docs = []
    for doc in _FALLBACK_DOCS:
        doc_words = doc.lower()
        score = sum(1 for w in query_words if w in doc_words)
        if score > 0:
            scored_docs.append((score, doc))
            
    scored_docs.sort(key=lambda x: x[0], reverse=True)
    matches = [doc for score, doc in scored_docs[:k]]
    
    if not matches and _FALLBACK_DOCS:
        # Fallback to returning default chunks if no words match
        return "\n\n".join(_FALLBACK_DOCS[:k])
        
    return "\n\n".join(matches) if matches else "No relevant background details found."

class HCPVectorStore:
    def search_similar(self, query: str, n_results: int = 3) -> str:
        return query_vector_db(query, k=n_results)
    
    def add_interaction(self, doc_dict: dict) -> bool:
        content = f"HCP: {doc_dict.get('hcp_name')} (ID: {doc_dict.get('hcp_id')}). specialty: {doc_dict.get('hcp_specialty')}. summary: {doc_dict.get('summary')}. notes: {doc_dict.get('notes')}"
        
        # Add to fallback memory list
        if content not in _FALLBACK_DOCS:
            _FALLBACK_DOCS.append(content)
            
        # Sanitize metadata for Chroma (Chroma does not support empty lists/complex types in metadata)
        metadata = {}
        for key, val in doc_dict.items():
            if val is None:
                continue
            if isinstance(val, (list, dict, set)):
                if val: # Only add if not empty
                    metadata[key] = json.dumps(list(val) if isinstance(val, (list, set)) else val)
            elif isinstance(val, (str, int, float, bool)):
                metadata[key] = val

        if CHROMA_AVAILABLE:
            try:
                global vectorstore, embeddings
                if 'vectorstore' not in globals() or vectorstore is None:
                    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
                    vectorstore = Chroma(
                        persist_directory=PERSIST_DIR,
                        embedding_function=embeddings,
                        collection_name=COLLECTION_NAME
                    )
                doc = Document(page_content=content, metadata=metadata)
                vectorstore.add_documents([doc])
                try:
                    vectorstore.persist()
                except Exception:
                    pass
                return True
            except Exception as e:
                logger.error(f"Failed to add to Chroma vector store: {e}")
        return True
