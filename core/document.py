"""
Document - Core data structure for document content.
"""
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
import hashlib


@dataclass
class Document:
    """Represents a document or document chunk."""
    
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    doc_id: Optional[str] = None
    
    def __post_init__(self):
        """Generate doc_id if not provided."""
        if self.doc_id is None:
            self.doc_id = self._generate_id()
    
    def _generate_id(self) -> str:
        """Generate unique ID based on content and metadata."""
        source = self.metadata.get("source", "unknown")
        page = self.metadata.get("page", self.metadata.get("slide", self.metadata.get("sheet", 0)))
        hash_input = f"{source}_{page}_{self.content[:100]}"
        return hashlib.md5(hash_input.encode()).hexdigest()
    
    @property
    def source(self) -> str:
        """Get source file path."""
        return self.metadata.get("source", "unknown")
    
    @property
    def file_type(self) -> str:
        """Get file type."""
        return self.metadata.get("file_type", "unknown")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "doc_id": self.doc_id,
            "content": self.content,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Document":
        """Create Document from dictionary."""
        return cls(
            content=data["content"],
            metadata=data.get("metadata", {}),
            doc_id=data.get("doc_id")
        )
    
    def __len__(self) -> int:
        """Return content length."""
        return len(self.content)
    
    def __str__(self) -> str:
        """String representation."""
        preview = self.content[:100] + "..." if len(self.content) > 100 else self.content
        return f"Document(source={self.source}, type={self.file_type}, preview='{preview}')"
