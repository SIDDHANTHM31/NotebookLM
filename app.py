"""
Streamlit web application for RAG NotebookLLM.
"""
# Load environment variables FIRST before any other imports
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from the project root
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)

import streamlit as st
import tempfile
import sys

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from main import RAGSystem, LOADERS, UPLOAD_DIR
from core.mind_map import MindMapGenerator
from core.podcast import PodcastGenerator

# Get API key
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

# Check for API key
if not GOOGLE_API_KEY:
    st.error("⚠️ GOOGLE_API_KEY not found! Please add your API key to the .env file.")
    st.info("Get your free API key at: https://makersuite.google.com/app/apikey")
    st.stop()

# Page configuration
st.set_page_config(
    page_title="RAG NotebookLLM",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E88E5;
        text-align: center;
        margin-bottom: 2rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_rag_system():
    """Get or create RAG system instance."""
    return RAGSystem()


def save_uploaded_file(uploaded_file) -> str:
    """Save uploaded file to disk and return path."""
    file_path = UPLOAD_DIR / uploaded_file.name
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return str(file_path)


def main():
    # Initialize RAG system
    rag = get_rag_system()
    
    # Header
    st.markdown('<p class="main-header">📚 RAG NotebookLLM</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Intelligent Document Analysis powered by Google Gemini</p>', unsafe_allow_html=True)
    
    # Sidebar
    with st.sidebar:
        st.header("📁 Document Management")
        
        # Supported formats
        supported_exts = [ext.replace(".", "") for ext in LOADERS.keys()]
        
        # File upload
        uploaded_files = st.file_uploader(
            "Upload Documents",
            type=supported_exts,
            accept_multiple_files=True,
            help="Supported formats: PDF, DOCX, XLSX, CSV, PPTX"
        )
        
        if uploaded_files:
            if st.button("🔄 Process Documents", type="primary"):
                with st.spinner("Processing documents... (may take a moment due to API rate limits)"):
                    try:
                        file_paths = []
                        for uploaded_file in uploaded_files:
                            file_path = save_uploaded_file(uploaded_file)
                            file_paths.append(file_path)
                        
                        result = rag.ingest_files(file_paths)
                        st.success(f"✅ Processed {result['files_processed']} files, created {result['total_documents']} chunks")
                    except Exception as e:
                        if "Rate limit" in str(e) or "429" in str(e):
                            st.error("⚠️ API rate limit reached. Please wait 1-2 minutes and try again with fewer files.")
                        else:
                            st.error(f"Error: {str(e)}")
        
        st.divider()
        
        # Vector store stats
        st.header("📊 Database Stats")
        stats = rag.get_stats()
        st.metric("Total Chunks", stats['total_chunks'])
        st.metric("Unique Files", stats['unique_sources'])
        
        if stats.get('source_files'):
            with st.expander("📄 Indexed Documents"):
                for doc in stats['source_files']:
                    st.write(f"• {Path(doc).name}")
        
        st.divider()
        
        # Clear database
        if st.button("🗑️ Clear Database", type="secondary"):
            rag.clear()
            st.success("Database cleared!")
            st.rerun()
    
    # Main content area with tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["💬 Chat & Q&A", "🧠 Mind Map", "🎙️ Podcast", "📊 Analysis", "📂 Document Explorer"])
    
    # Tab 1: Chat & Q&A
    with tab1:
        st.header("Ask Questions About Your Documents")

        # Initialize conversation history in session state
        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []

        # Source filter dropdown
        source_options = ["All Documents"] + [Path(s).name for s in stats.get("source_files", [])]
        source_paths = [None] + stats.get("source_files", [])
        selected_source_idx = st.selectbox(
            "Filter by document:",
            range(len(source_options)),
            format_func=lambda i: source_options[i],
        )
        active_source_filter = source_paths[selected_source_idx]
        
        # Query input
        query = st.text_input(
            "Enter your question:",
            placeholder="What are the main topics discussed in the documents?"
        )
        
        col1, col2 = st.columns([1, 4])
        with col1:
            num_results = st.slider("Sources to use", 3, 10, 5)
        
        if st.button("🔍 Search", type="primary") and query:
            with st.spinner("Searching and generating answer..."):
                result = rag.iterative_query(query, k=num_results, source_filter=active_source_filter)
                
                # Save to conversation history
                st.session_state.chat_history.append({
                    "question": query,
                    "answer": result["answer"],
                    "iterations": result["iterations_used"],
                    "chunks": result["chunks_used"],
                    "source_filter": source_options[selected_source_idx],
                })

                # Display answer
                st.markdown("### Answer")
                st.write(result['answer'])
                
                # Display iterations info
                st.info(f"Used {result['iterations_used']} iteration(s) and {result['chunks_used']} chunks")

        # Display conversation history
        if st.session_state.chat_history:
            st.divider()
            st.markdown("### 💬 Conversation History")
            if st.button("🗑️ Clear History"):
                st.session_state.chat_history = []
                st.rerun()
            for i, entry in enumerate(reversed(st.session_state.chat_history)):
                with st.expander(f"Q: {entry['question']}" + (f"  _(filtered: {entry['source_filter']})_" if entry['source_filter'] != "All Documents" else ""), expanded=(i == 0)):
                    st.markdown(entry["answer"])
                    st.caption(f"Iterations: {entry['iterations']} | Chunks: {entry['chunks']}")
    
    # Tab 2: Mind Map
    with tab2:
        st.header("🧠 Mind Map Generator")
        st.write("Generate interactive mind maps visualizing document structure and connections.")
        
        if stats['total_chunks'] == 0:
            st.warning("⚠️ Please upload and process documents first.")
        else:
            col1, col2 = st.columns(2)
            
            with col1:
                map_topic = st.text_input(
                    "Topic (optional):", 
                    placeholder="Leave empty for full overview"
                )
            
            with col2:
                map_name = st.text_input("Mind map name:", value="document_mind_map")
            
            if st.button("🗺️ Generate Mind Map", type="primary"):
                with st.spinner("Generating mind map..."):
                    try:
                        mind_map_gen = MindMapGenerator(rag)
                        result = mind_map_gen.generate_mind_map(
                            topic=map_topic if map_topic else None,
                            output_name=map_name
                        )
                        
                        if 'error' not in result:
                            st.success(f"✅ Mind map generated with {result['nodes']} nodes and {result['edges']} edges")
                            
                            # Display the mind map
                            if 'output_path' in result and os.path.exists(result['output_path']):
                                with open(result['output_path'], 'r') as f:
                                    html_content = f.read()
                                st.components.v1.html(html_content, height=750, scrolling=True)
                                
                                # Download button
                                st.download_button(
                                    "📥 Download Mind Map (HTML)",
                                    html_content,
                                    file_name=f"{map_name}.html",
                                    mime="text/html"
                                )
                        else:
                            st.error(result['error'])
                    except Exception as e:
                        st.error(f"Error generating mind map: {str(e)}")
    
    # Tab 3: Podcast
    with tab3:
        st.header("🎙️ Podcast Generator")
        st.write("Generate a conversational 2-host podcast from your documents.")

        if stats['total_chunks'] == 0:
            st.warning("⚠️ Please upload and process documents first.")
        else:
            col1, col2, col3 = st.columns(3)

            with col1:
                podcast_topic = st.text_input(
                    "Podcast Topic:",
                    placeholder="e.g. Key lessons from Atomic Habits",
                    help="Enter a topic to focus the podcast conversation on."
                )

            with col2:
                speaker_a = st.text_input("Speaker A Name:", value="Arjun")

            with col3:
                speaker_b = st.text_input("Speaker B Name:", value="Maya")

            create_audio = st.checkbox("🔊 Generate Audio", value=True, help="Generate an MP3 audio file of the podcast conversation.")

            if st.button("🎙️ Generate Podcast", type="primary"):
                if not podcast_topic.strip():
                    st.error("Please enter a topic for the podcast.")
                else:
                    with st.spinner("Generating podcast script and audio... This may take a minute."):
                        try:
                            podcast_gen = PodcastGenerator(rag)
                            result = podcast_gen.generate_podcast(
                                topic=podcast_topic,
                                create_audio=create_audio,
                                speaker_a=speaker_a,
                                speaker_b=speaker_b,
                            )

                            if 'error' in result:
                                st.error(result['error'])
                            else:
                                st.success(f"✅ Podcast generated for topic: **{result['topic']}**")

                                if result.get('audio_warning'):
                                    st.warning(result['audio_warning'])

                                # Display the script
                                with st.expander("📜 View Podcast Script", expanded=True):
                                    st.text(result['script'])

                                # Download script
                                st.download_button(
                                    "📥 Download Script (.txt)",
                                    result['script'],
                                    file_name=f"podcast_{podcast_topic[:30]}.txt",
                                    mime="text/plain",
                                )

                                # Audio playback and download
                                if result.get('audio_path') and os.path.exists(result['audio_path']):
                                    st.markdown("### 🔊 Listen to the Podcast")
                                    with open(result['audio_path'], 'rb') as audio_file:
                                        audio_bytes = audio_file.read()
                                    st.audio(audio_bytes, format="audio/mp3")

                                    st.download_button(
                                        "📥 Download Audio (.mp3)",
                                        audio_bytes,
                                        file_name=f"podcast_{podcast_topic[:30]}.mp3",
                                        mime="audio/mpeg",
                                    )
                                elif result.get('audio_error'):
                                    st.warning(f"Audio generation issue: {result['audio_error']}")

                        except Exception as e:
                            st.error(f"Error generating podcast: {str(e)}")
    
    # Tab 4: Analysis
    with tab4:
        st.header("📊 Document Analysis")
        
        if stats['total_chunks'] == 0:
            st.info("Upload and process documents to see analysis options.")
        else:
            st.write(f"You have **{stats['total_chunks']}** chunks from **{stats['unique_sources']}** files.")
            
            # Quick analysis
            if st.button("🔍 Generate Summary"):
                with st.spinner("Analyzing documents..."):
                    result = rag.iterative_query("Provide a comprehensive summary of all the documents, including main topics, key points, and important information.")
                    st.markdown("### Document Summary")
                    st.write(result['answer'])
                    st.info(f"Used {result['iterations_used']} iteration(s) and {result['chunks_used']} chunks")

    # Tab 5: Document Explorer
    with tab5:
        st.header("📂 Document Explorer")
        st.write("Browse and preview the content that has been ingested into the knowledge base.")

        if stats['total_chunks'] == 0:
            st.info("No documents ingested yet. Upload files from the sidebar to get started.")
        else:
            # Per-source breakdown
            all_data = rag.collection.get(include=["documents", "metadatas"])
            source_map: dict = {}
            for doc_text, meta in zip(all_data["documents"], all_data["metadatas"]):
                src = meta.get("source", "unknown")
                source_map.setdefault(src, []).append({"text": doc_text, "meta": meta})

            for src, chunks in source_map.items():
                file_name = Path(src).name
                with st.expander(f"📄 {file_name}  —  {len(chunks)} chunk(s)"):
                    for idx, chunk in enumerate(chunks):
                        page = chunk["meta"].get("page", "–")
                        preview = chunk["text"][:500] + ("..." if len(chunk["text"]) > 500 else "")
                        st.markdown(f"**Chunk {idx + 1}** (page {page})")
                        st.code(preview, language=None)

            # Delete individual source
            st.divider()
            st.subheader("🗑️ Remove a Source")
            del_options = [Path(s).name for s in source_map.keys()]
            del_paths = list(source_map.keys())
            if del_options:
                selected_del = st.selectbox("Select source to remove:", range(len(del_options)), format_func=lambda i: del_options[i], key="del_source")
                if st.button("Remove Selected Source", type="secondary"):
                    # Delete all chunk IDs belonging to this source
                    ids_to_delete = [
                        all_data["ids"][i]
                        for i, m in enumerate(all_data["metadatas"])
                        if m.get("source") == del_paths[selected_del]
                    ]
                    if ids_to_delete:
                        rag.collection.delete(ids=ids_to_delete)
                        st.success(f"Removed {len(ids_to_delete)} chunk(s) from **{del_options[selected_del]}**.")
                        st.rerun()


if __name__ == "__main__":
    main()
