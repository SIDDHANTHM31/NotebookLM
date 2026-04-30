# RAG NotebookLLM

A comprehensive RAG (Retrieval-Augmented Generation) system that processes multiple document formats, analyzes interconnections between files, generates interactive mind maps, and creates podcasts from your documents.

## Features

### 📄 Document Processing
- **PDF** - Full text extraction with table detection
- **DOCX** - Word documents with heading structure preservation
- **XLSX/XLS** - Excel spreadsheets with multi-sheet support
- **CSV** - Automatic delimiter detection
- **PPTX** - PowerPoint with slide structure and speaker notes

### 🔍 RAG System
- Semantic search using OpenAI embeddings
- ChromaDB vector store for persistent storage
- Context-aware question answering
- Source citation and confidence scoring

### 🔗 Document Interconnections
- Automatic relationship detection between documents
- Shared topic identification
- Entity correlation across files
- Complementary information discovery

### 🧠 Mind Map Generation
- Interactive HTML visualizations using PyVis
- Document structure mapping
- Topic and concept hierarchies
- Sequential flow diagrams

### 🎙️ Podcast Generation
- Multiple podcast styles (educational, conversational, storytelling, etc.)
- OpenAI TTS integration for audio generation
- Customizable duration
- Script export

## Installation

1. **Clone the repository**
```bash
cd "RAG NotebookLLM"
```

2. **Create and activate virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment**
```bash
cp .env.example .env
# Edit .env and add your API keys
```

## Configuration

Edit the `.env` file with your API keys:

```env
OPENAI_API_KEY=your_openai_api_key_here
ELEVENLABS_API_KEY=your_elevenlabs_api_key_here  # Optional
```

## Usage

### Web Interface (Recommended)

Launch the Streamlit app:

```bash
streamlit run app.py
```

Then open http://localhost:8501 in your browser.

### Python API

```python
from src.core.rag_engine import RAGEngine
from src.core.vector_store import VectorStore
from src.generators.mind_map import MindMapGenerator
from src.generators.podcast import PodcastGenerator

# Initialize
vector_store = VectorStore()
rag_engine = RAGEngine(vector_store)

# Ingest documents
rag_engine.ingest_files(["document1.pdf", "report.xlsx", "presentation.pptx"])

# Ask questions
result = rag_engine.query("What are the main findings?")
print(result['answer'])

# Find connections between documents
connections = rag_engine.find_connections()
print(connections['connections'])

# Generate mind map
mind_map = MindMapGenerator(vector_store)
result = mind_map.generate_mind_map(output_name="my_mindmap")
print(f"Mind map saved to: {result['output_path']}")

# Generate podcast
podcast = PodcastGenerator(vector_store)
result = podcast.generate_podcast(
    topic="project summary",
    style="educational",
    duration_minutes=5
)
print(f"Podcast saved to: {result['audio_path']}")
```

## Project Structure

```
RAG NotebookLLM/
├── app.py                 # Streamlit web application
├── requirements.txt       # Python dependencies
├── .env.example          # Environment configuration template
├── README.md             # This file
├── src/
│   ├── config.py         # Configuration settings
│   ├── core/
│   │   ├── document_processor.py  # Multi-format document processing
│   │   ├── vector_store.py        # ChromaDB vector storage
│   │   └── rag_engine.py          # RAG query engine
│   ├── parsers/
│   │   ├── base_parser.py    # Base parser class
│   │   ├── pdf_parser.py     # PDF extraction
│   │   ├── docx_parser.py    # Word document extraction
│   │   ├── excel_parser.py   # Excel extraction
│   │   ├── csv_parser.py     # CSV extraction
│   │   └── ppt_parser.py     # PowerPoint extraction
│   └── generators/
│       ├── mind_map.py       # Mind map visualization
│       └── podcast.py        # Podcast audio generation
└── data/
    ├── uploads/          # Uploaded documents
    ├── chroma_db/        # Vector database storage
    └── outputs/
        ├── mindmaps/     # Generated mind maps
        └── podcasts/     # Generated podcasts
```

## API Reference

### RAGEngine

| Method | Description |
|--------|-------------|
| `ingest_files(file_paths)` | Process and index documents |
| `query(question, n_results)` | Ask questions about documents |
| `analyze_documents()` | Get comprehensive analysis |
| `find_connections()` | Find inter-document relationships |
| `get_document_topics(file_name)` | Extract topics from specific file |

### MindMapGenerator

| Method | Description |
|--------|-------------|
| `generate_mind_map(output_name)` | Create full document mind map |
| `generate_sequential_map(topic, output_name)` | Create topic flow diagram |
| `export_graph_data()` | Export graph as JSON |

### PodcastGenerator

| Method | Description |
|--------|-------------|
| `generate_podcast(topic, style, duration)` | Generate full podcast with audio |
| `generate_script_only(topic, style, duration)` | Generate script without audio |
| `create_episode_series(topics, style, duration)` | Create multiple episodes |
| `get_available_styles()` | List podcast styles |

## Podcast Styles

- **educational** - Clear, informative explanations
- **conversational** - Two-host discussion format
- **storytelling** - Narrative approach
- **summary** - Concise key points
- **interview** - Q&A format

## Requirements

- Python 3.9+
- OpenAI API key (required)
- ElevenLabs API key (optional, for enhanced voices)
- ffmpeg (optional, for audio processing)

## License

MIT License
