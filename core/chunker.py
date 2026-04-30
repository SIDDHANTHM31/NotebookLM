"""
Text Chunker - Split documents into smaller overlapping chunks for better RAG retrieval.
"""
from typing import List
from core.document import Document


class TextChunker:
    """Split documents into smaller, overlapping chunks."""

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 150):
        """
        Args:
            chunk_size: Target number of characters per chunk.
            chunk_overlap: Number of overlapping characters between consecutive chunks.
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_documents(self, documents: List[Document]) -> List[Document]:
        """Split a list of documents into smaller chunks, preserving metadata."""
        chunks: List[Document] = []
        for doc in documents:
            doc_chunks = self._split_document(doc)
            chunks.extend(doc_chunks)
        return chunks

    def _split_document(self, document: Document) -> List[Document]:
        """Split a single document into chunks."""
        text = document.content.strip()
        if not text:
            return []

        # If the document is already small enough, return as-is
        if len(text) <= self.chunk_size:
            return [document]

        # Split on paragraph boundaries first, then fall back to sentences
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        raw_chunks: List[str] = []
        current_chunk = ""

        for para in paragraphs:
            # If a single paragraph exceeds chunk_size, split it by sentences
            if len(para) > self.chunk_size:
                if current_chunk:
                    raw_chunks.append(current_chunk.strip())
                    current_chunk = ""
                sentence_chunks = self._split_by_sentences(para)
                raw_chunks.extend(sentence_chunks)
                continue

            if len(current_chunk) + len(para) + 2 > self.chunk_size:
                if current_chunk:
                    raw_chunks.append(current_chunk.strip())
                # Start new chunk with overlap from previous
                overlap_text = self._get_overlap(current_chunk)
                current_chunk = overlap_text + para
            else:
                current_chunk = (current_chunk + "\n\n" + para).strip()

        if current_chunk.strip():
            raw_chunks.append(current_chunk.strip())

        # Create Document objects for each chunk
        result: List[Document] = []
        for idx, chunk_text in enumerate(raw_chunks):
            if not chunk_text:
                continue
            metadata = {**document.metadata, "chunk_index": idx, "total_chunks": len(raw_chunks)}
            result.append(Document(content=chunk_text, metadata=metadata))

        return result if result else [document]

    def _split_by_sentences(self, text: str) -> List[str]:
        """Split text by sentence boundaries when paragraphs are too large."""
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)

        chunks: List[str] = []
        current = ""
        for sentence in sentences:
            if len(current) + len(sentence) + 1 > self.chunk_size:
                if current:
                    chunks.append(current.strip())
                overlap_text = self._get_overlap(current)
                current = overlap_text + sentence
            else:
                current = (current + " " + sentence).strip()

        if current.strip():
            chunks.append(current.strip())

        return chunks

    def _get_overlap(self, text: str) -> str:
        """Extract the trailing overlap portion of text."""
        if not text or self.chunk_overlap <= 0:
            return ""
        overlap = text[-self.chunk_overlap:]
        # Try to start at a word boundary
        space_idx = overlap.find(" ")
        if space_idx != -1 and space_idx < len(overlap) - 10:
            overlap = overlap[space_idx + 1:]
        return overlap + " "
