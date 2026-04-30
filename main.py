"""
RAG NotebookLLM - Main Application (Iterative RAG Version)
Document Analysis powered by Google Gemini + ChromaDB
"""

import os
import sys
import time
from pathlib import Path
from typing import List, Dict, Any

from dotenv import load_dotenv
load_dotenv()

from google import genai
from google.genai import errors as genai_errors
import chromadb
from chromadb.config import Settings
from groq import Groq

from core.document import Document
from core.chunker import TextChunker
from ingest import PDFLoader, DOCXLoader, PPTXLoader, ExcelLoader, CSVLoader, ImageLoader

# -------------------- Configuration --------------------

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DATA_DIR = Path(__file__).parent / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
CHROMA_DIR = DATA_DIR / "chroma_db"

EMBEDDING_MODEL = "gemini-embedding-001"  # Google for embeddings
GROQ_MODEL = "llama-3.3-70b-versatile"    # Groq for text generation (free, fast)

# Context limits (Groq free tier has 12k token limit)
MAX_CONTEXT_CHARS = 8000  # ~2000 tokens, leave room for prompt and response

# Rate limiting settings
MAX_RETRIES = 10
BASE_DELAY = 2  
MAX_DELAY = 60  
DELAY_BETWEEN_EMBEDDINGS = 1.5  # seconds between each embedding call

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DIR.mkdir(parents=True, exist_ok=True)

LOADERS = {
    ".pdf": PDFLoader,
    ".docx": DOCXLoader,
    ".pptx": PPTXLoader,
    ".xlsx": ExcelLoader,
    ".xls": ExcelLoader,
    ".csv": CSVLoader,
    ".png": ImageLoader,
    ".jpg": ImageLoader,
    ".jpeg": ImageLoader,
    ".webp": ImageLoader,
}

# -------------------- RAG System --------------------

class RAGSystem:

    def __init__(self):
        # Google client for embeddings
        self.google_client = genai.Client(api_key=GOOGLE_API_KEY)
        
        # Groq client for text generation
        self.groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

        self.chroma_client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=Settings(anonymized_telemetry=False)
        )

        self.collection = self.chroma_client.get_or_create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"}
        )

        # Text chunker for splitting large documents
        self.chunker = TextChunker(chunk_size=800, chunk_overlap=150)

    # -------------------- Rate Limited API Calls --------------------

    def _call_with_retry(self, func, *args, **kwargs):
        """Call a function with exponential backoff retry on rate limit errors."""
        for attempt in range(MAX_RETRIES):
            try:
                return func(*args, **kwargs)
            except genai_errors.ClientError as e:
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                    if attempt < MAX_RETRIES - 1:
                        delay = min(BASE_DELAY * (2 ** attempt), MAX_DELAY)
                        print(f"Rate limited. Waiting {delay}s before retry {attempt + 1}/{MAX_RETRIES}...")
                        time.sleep(delay)
                    else:
                        raise Exception(f"Rate limit exceeded after {MAX_RETRIES} retries. Please wait a few minutes and try again.")
                else:
                    raise e
        return None

    # -------------------- Text Generation (Groq) --------------------

    def _generate_text(self, prompt: str) -> str:
        """Generate text using Groq (free, fast) or fallback to Google."""
        if self.groq_client:
            # Use Groq (recommended - free and fast)
            response = self.groq_client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=2048
            )
            return response.choices[0].message.content
        else:
            # Fallback to Google (may hit rate limits)
            def _google_generate():
                return self.google_client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt
                ).text
            return self._call_with_retry(_google_generate)

    # -------------------- Ingestion --------------------

    def _get_ingested_sources(self) -> set:
        """Return the set of source file paths already in the vector store."""
        if self.collection.count() == 0:
            return set()
        all_meta = self.collection.get(include=["metadatas"])
        return {m["source"] for m in all_meta["metadatas"] if m.get("source")}

    def ingest_file(self, file_path: str) -> Dict[str, Any]:
        path = Path(file_path)
        ext = path.suffix.lower()

        if ext not in LOADERS:
            return {"error": f"Unsupported file type: {ext}"}

        # Deduplication: skip if already ingested
        ingested = self._get_ingested_sources()
        if file_path in ingested or str(path) in ingested:
            return {
                "file": path.name,
                "documents_created": 0,
                "status": "skipped (already ingested)"
            }

        loader_cls = LOADERS[ext]
        # ImageLoader needs special handling for its optional analyzer arg
        if loader_cls is ImageLoader:
            loader = loader_cls(file_path, image_analyzer=self._analyze_image)
        else:
            loader = loader_cls(file_path)
        documents = loader.load()

        if not documents:
            return {"error": "No content extracted"}

        # Chunk documents for better retrieval
        chunked_documents = self.chunker.chunk_documents(documents)

        self._add_documents(chunked_documents)

        return {
            "file": path.name,
            "documents_created": len(chunked_documents),
            "status": "success"
        }

    def ingest_files(self, file_paths: List[str]) -> Dict[str, Any]:
        results, total = [], 0
        for fp in file_paths:
            r = self.ingest_file(fp)
            results.append(r)
            total += r.get("documents_created", 0)

        return {
            "files_processed": len(file_paths),
            "total_documents": total,
            "results": results
        }

    def _add_documents(self, documents: List[Document]) -> None:
        for doc in documents:
            embedding = self._embed(doc.content)
            metadata = {
                "source": str(doc.metadata.get("source", "")),
                "file_type": str(doc.metadata.get("file_type", "")),
                "page": int(doc.metadata.get("page", doc.metadata.get("slide", 0))),
            }

            self.collection.add(
                ids=[doc.doc_id],
                embeddings=[embedding],
                documents=[doc.content],
                metadatas=[metadata]
            )
            
            # Small delay between embeddings to avoid rate limits
            time.sleep(DELAY_BETWEEN_EMBEDDINGS)

    # -------------------- Embeddings (Google) --------------------

    def _embed(self, text: str) -> List[float]:
        def _do_embed():
            res = self.google_client.models.embed_content(
                model=EMBEDDING_MODEL,
                contents=text
            )
            return res.embeddings[0].values
        
        return self._call_with_retry(_do_embed)

    # -------------------- Iterative RAG --------------------

    def _truncate_context(self, context_list: List[str], max_chars: int = MAX_CONTEXT_CHARS) -> str:
        """Truncate context to fit within token limits."""
        result = []
        total_chars = 0
        for chunk in context_list:
            if total_chars + len(chunk) > max_chars:
                # Add partial chunk if there's room
                remaining = max_chars - total_chars
                if remaining > 200:  # Only add if meaningful
                    result.append(chunk[:remaining] + "...")
                break
            result.append(chunk)
            total_chars += len(chunk) + 1  # +1 for newline
        return chr(10).join(result)

    def iterative_query(
        self,
        question: str,
        max_iterations: int = 3,
        k: int = 5,
        source_filter: str = None,
    ) -> Dict[str, Any]:
        """
        Iterative RAG:
        retrieve → reason → refine query → retrieve → answer
        Optionally filter by source file.
        """

        accumulated_context = []
        seen_doc_ids = set()
        current_query = question

        for step in range(max_iterations):
            query_embedding = self._embed(current_query)

            query_kwargs = dict(
                query_embeddings=[query_embedding],
                n_results=k,
                include=["documents", "metadatas"],
            )
            if source_filter:
                query_kwargs["where"] = {"source": source_filter}

            results = self.collection.query(**query_kwargs)

            new_docs = []
            for i, doc in enumerate(results["documents"][0]):
                doc_id = results["ids"][0][i]
                if doc_id not in seen_doc_ids:
                    seen_doc_ids.add(doc_id)
                    meta = results["metadatas"][0][i]
                    # Truncate individual chunks to max 1500 chars
                    truncated_doc = doc[:1500] + "..." if len(doc) > 1500 else doc
                    new_docs.append(
                        f"[Source: {meta['source']}]\n{truncated_doc}"
                    )

            if not new_docs:
                break

            accumulated_context.extend(new_docs)

            # Truncate context for reasoning prompt
            context_str = self._truncate_context(accumulated_context)

            # Ask LLM if more information is needed
            reasoning_prompt = f"""You are analyzing retrieved information to answer a question.

Question: {question}

Current context:
{context_str}

Is any important concept missing to fully answer the question?
If yes, respond with a refined search query (max 10 words).
If no, respond with: ENOUGH"""

            reasoning = self._generate_text(reasoning_prompt).strip()

            if "ENOUGH" in reasoning.upper():
                break

            current_query = reasoning

        # Final answer generation with truncated context
        final_context = self._truncate_context(accumulated_context)
        final_prompt = f"""Using the following context, answer the question accurately.

Context:
{final_context}

Question: {question}

Provide a structured, accurate answer grounded only in the context."""

        final_answer = self._generate_text(final_prompt)

        return {
            "answer": final_answer,
            "iterations_used": step + 1,
            "chunks_used": len(accumulated_context)
        }

    # -------------------- Utilities --------------------

    def _analyze_image(self, image_path: str) -> str:
        """Analyze an image using Google Gemini's vision capabilities."""
        try:
            import base64
            with open(image_path, "rb") as f:
                image_bytes = f.read()
            b64 = base64.b64encode(image_bytes).decode("utf-8")
            ext = Path(image_path).suffix.lower().strip(".")
            mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")

            def _do_analyze():
                return self.google_client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=[
                        {"text": "Describe this image in detail. Extract any visible text, tables, charts, diagrams, or key information."},
                        {"inline_data": {"mime_type": mime, "data": b64}},
                    ],
                ).text
            return self._call_with_retry(_do_analyze)
        except Exception as e:
            return f"Image analysis failed: {str(e)}"

    def get_stats(self) -> Dict[str, Any]:
        count = self.collection.count()
        if count == 0:
            return {"total_chunks": 0, "unique_sources": 0, "source_files": []}

        all_data = self.collection.get(include=["metadatas"])
        sources = list(set(m["source"] for m in all_data["metadatas"]))

        return {
            "total_chunks": count,
            "unique_sources": len(sources),
            "source_files": sources
        }

    def clear(self) -> None:
        self.chroma_client.delete_collection("documents")
        self.collection = self.chroma_client.create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"}
        )

# -------------------- CLI --------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Iterative RAG NotebookLLM")
    parser.add_argument("--ingest", nargs="+", help="Files to ingest")
    parser.add_argument("--query", type=str, help="Question to ask")
    parser.add_argument("--stats", action="store_true")
    parser.add_argument("--clear", action="store_true")

    args = parser.parse_args()

    if not GOOGLE_API_KEY:
        print("GOOGLE_API_KEY not set")
        sys.exit(1)

    rag = RAGSystem()

    if args.clear:
        rag.clear()
        print("Database cleared")

    if args.ingest:
        res = rag.ingest_files(args.ingest)
        print(f"Ingested {res['total_documents']} documents")

    if args.query:
        res = rag.iterative_query(args.query)
        print("\nAnswer:\n", res["answer"])
        print(f"\nIterations: {res['iterations_used']} | Chunks used: {res['chunks_used']}")

    if args.stats:
        print(rag.get_stats())

if __name__ == "__main__":
    main()
