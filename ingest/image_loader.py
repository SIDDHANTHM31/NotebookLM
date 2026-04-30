"""
Image Loader - Extract information from image files.
"""
from pathlib import Path
from typing import Callable, List, Optional

from core.document import Document


class ImageLoader:
    """Load and parse image files into Document objects."""

    def __init__(self, file_path: str, image_analyzer: Optional[Callable[[str], str]] = None):
        self.file_path = file_path
        self.image_analyzer = image_analyzer

    def load(self) -> List[Document]:
        """Load image and return list with a single Document object."""
        extracted_text = ""
        if self.image_analyzer:
            extracted_text = self.image_analyzer(self.file_path).strip()

        file_name = Path(self.file_path).name
        if not extracted_text:
            extracted_text = f"Image file: {file_name}. No readable text or details were extracted."

        doc = Document(
            content=extracted_text,
            metadata={
                "source": self.file_path,
                "file_type": "image",
                "image_path": self.file_path,
                "is_image": True,
            },
        )

        return [doc]
