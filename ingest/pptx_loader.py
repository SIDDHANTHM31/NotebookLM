"""
PPTX Loader - Extract text from PowerPoint presentations.
"""
from pptx import Presentation
from typing import List
from core.document import Document


class PPTXLoader:
    """Load and parse PowerPoint presentations."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
    
    def load(self) -> List[Document]:
        """Load PPTX and return list of Document objects."""
        documents = []
        prs = Presentation(self.file_path)
        
        for slide_num, slide in enumerate(prs.slides, 1):
            slide_content = []
            slide_title = ""
            
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    # Check if it's the title
                    if shape.is_placeholder and shape.placeholder_format.type == 1:
                        slide_title = shape.text
                    slide_content.append(shape.text)
                
                # Extract table content
                if shape.has_table:
                    table_text = self._extract_table(shape.table)
                    if table_text:
                        slide_content.append(f"[Table]\n{table_text}")
            
            if slide_content:
                documents.append(Document(
                    content="\n\n".join(slide_content),
                    metadata={
                        "source": self.file_path,
                        "slide": slide_num,
                        "title": slide_title,
                        "total_slides": len(prs.slides),
                        "file_type": "pptx"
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
