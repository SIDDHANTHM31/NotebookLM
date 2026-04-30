"""
CSV Loader - Extract data from CSV files.
"""
import pandas as pd
from typing import List
from core.document import Document


class CSVLoader:
    """Load and parse CSV files."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
    
    def load(self) -> List[Document]:
        """Load CSV file and return list of Document objects."""
        documents = []
        
        # Try different encodings
        encodings = ['utf-8', 'latin-1', 'cp1252']
        df = None
        
        for encoding in encodings:
            try:
                df = pd.read_csv(self.file_path, encoding=encoding)
                break
            except UnicodeDecodeError:
                continue
        
        if df is None or df.empty:
            return documents
        
        # Convert to text
        content = self._dataframe_to_text(df)
        
        documents.append(Document(
            content=content,
            metadata={
                "source": self.file_path,
                "rows": len(df),
                "columns": len(df.columns),
                "column_names": list(df.columns),
                "file_type": "csv"
            }
        ))
        
        return documents
    
    def _dataframe_to_text(self, df: pd.DataFrame) -> str:
        """Convert DataFrame to readable text format."""
        lines = [f"Columns: {', '.join(df.columns.astype(str))}", ""]
        
        # Add column headers
        headers = " | ".join(str(col) for col in df.columns)
        lines.append(headers)
        lines.append("-" * len(headers))
        
        # Add rows (limit to first 100 rows)
        for idx, row in df.head(100).iterrows():
            row_text = " | ".join(str(val) if pd.notna(val) else "" for val in row)
            lines.append(row_text)
        
        if len(df) > 100:
            lines.append(f"... and {len(df) - 100} more rows")
        
        return "\n".join(lines)
