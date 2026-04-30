"""
DOCX Loader - Extract text from Word documents.
"""
from docx import Document as DocxDocument
from typing import List
from core.document import Document


class DOCXLoader:
    """Load and parse DOCX documents."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
    
    def load(self) -> List[Document]:
        """Load DOCX and return list of Document objects."""
        documents = []
        doc = DocxDocument(self.file_path)
        
        current_section = ""
        current_content = []
        section_num = 0
        
        for para in doc.paragraphs:
            # Check if it's a heading
            if para.style.name.startswith('Heading'):
                # Save previous section
                if current_content:
                    documents.append(Document(
                        content="\n".join(current_content),
                        metadata={
                            "source": self.file_path,
                            "section": current_section or "Introduction",
                            "section_num": section_num,
                            "file_type": "docx"
                        }
                    ))
                    section_num += 1
                
                current_section = para.text
                current_content = [para.text]
            else:
                if para.text.strip():
                    current_content.append(para.text)
        
        # Save last section
        if current_content:
            documents.append(Document(
                content="\n".join(current_content),
                metadata={
                    "source": self.file_path,
                    "section": current_section or "Content",
                    "section_num": section_num,
                    "file_type": "docx"
                }
            ))
        
        # Extract tables
        for table_num, table in enumerate(doc.tables, 1):
            table_content = self._extract_table(table)
            if table_content:
                documents.append(Document(
                    content=table_content,
                    metadata={
                        "source": self.file_path,
                        "section": f"Table {table_num}",
                        "file_type": "docx"
                    }
                ))
        
        return documents
    
    def _extract_table(self, table) -> str:
        """Extract table content as formatted text."""
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(" | ".join(cells))
        return "\n".join(rows)
