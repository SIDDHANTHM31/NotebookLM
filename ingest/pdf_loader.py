"""
PDF Loader - Extract text and tables from PDF files.
"""
import pdfplumber
from typing import List, Dict, Any
from core.document import Document


class PDFLoader:
    """Load and parse PDF documents."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
    
    def load(self) -> List[Document]:
        """Load PDF and return list of Document objects."""
        documents = []
        
        with pdfplumber.open(self.file_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                # Extract text
                text = page.extract_text() or ""
                
                # Extract tables
                tables = page.extract_tables()
                table_text = ""
                if tables:
                    for table in tables:
                        table_text += self._format_table(table) + "\n\n"
                
                # Combine text and tables
                content = text
                if table_text:
                    content += f"\n\n[Tables on page {page_num}]\n{table_text}"
                
                if content.strip():
                    doc = Document(
                        content=content,
                        metadata={
                            "source": self.file_path,
                            "page": page_num,
                            "total_pages": len(pdf.pages),
                            "file_type": "pdf"
                        }
                    )
                    documents.append(doc)
        
        return documents
    
    def _format_table(self, table: List[List]) -> str:
        """Format table as readable text."""
        if not table:
            return ""
        
        formatted_rows = []
        for row in table:
            cleaned_row = [str(cell) if cell else "" for cell in row]
            formatted_rows.append(" | ".join(cleaned_row))
        
        return "\n".join(formatted_rows)
