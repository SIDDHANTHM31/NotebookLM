"""
Excel Loader - Extract data from Excel spreadsheets.
"""
import pandas as pd
from typing import List
from core.document import Document


class ExcelLoader:
    """Load and parse Excel spreadsheets."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
    
    def load(self) -> List[Document]:
        """Load Excel file and return list of Document objects."""
        documents = []
        
        # Read all sheets
        xl = pd.ExcelFile(self.file_path)
        
        for sheet_name in xl.sheet_names:
            df = pd.read_excel(xl, sheet_name=sheet_name)
            
            if df.empty:
                continue
            
            # Convert dataframe to text
            content = self._dataframe_to_text(df, sheet_name)
            
            documents.append(Document(
                content=content,
                metadata={
                    "source": self.file_path,
                    "sheet": sheet_name,
                    "rows": len(df),
                    "columns": len(df.columns),
                    "file_type": "excel"
                }
            ))
        
        return documents
    
    def _dataframe_to_text(self, df: pd.DataFrame, sheet_name: str) -> str:
        """Convert DataFrame to readable text format."""
        lines = [f"Sheet: {sheet_name}", f"Columns: {', '.join(df.columns.astype(str))}", ""]
        
        # Add column headers
        headers = " | ".join(str(col) for col in df.columns)
        lines.append(headers)
        lines.append("-" * len(headers))
        
        # Add rows (limit to first 100 rows for large sheets)
        for idx, row in df.head(100).iterrows():
            row_text = " | ".join(str(val) if pd.notna(val) else "" for val in row)
            lines.append(row_text)
        
        if len(df) > 100:
            lines.append(f"... and {len(df) - 100} more rows")
        
        return "\n".join(lines)
