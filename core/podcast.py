"""
Podcast Generator - Create 2-host conversational podcast scripts from indexed documents.
"""
from datetime import datetime
import json
import os
from pathlib import Path
import ssl
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import re
import urllib.error
import urllib.request

import certifi
from gtts import gTTS
from pydub import AudioSegment

DATA_DIR = Path(__file__).parent.parent / "data"
PODCAST_DIR = DATA_DIR / "outputs" / "podcasts"
PODCAST_DIR.mkdir(parents=True, exist_ok=True)


class PodcastGenerator:
    """Generate topic-based podcast script and optional audio."""

    def __init__(self, rag_system):
        self.rag = rag_system
        self.elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
        self.elevenlabs_male_voice_id = os.getenv("ELEVENLABS_MALE_VOICE_ID", "pNInz6obpgDQGcFmaJgB").strip()
        self.elevenlabs_female_voice_id = os.getenv("ELEVENLABS_FEMALE_VOICE_ID", "21m00Tcm4TlvDq8ikWAM").strip()

    def generate_podcast(
        self,
        topic: str,
        create_audio: bool = True,
        speaker_a: str = "Arjun",
        speaker_b: str = "Maya",
    ) -> Dict[str, Any]:
        """Generate a 2-speaker conversational podcast from indexed docs."""
        if not topic.strip():
            return {"error": "Topic is required"}

        context = self._build_context(topic)
        if not context.strip():
            return {"error": "No indexed content available. Please process documents first."}

        script = self._generate_script(topic, context, speaker_a, speaker_b)
        if not script.strip():
            return {"error": "Failed to generate podcast script"}

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_topic = self._safe_filename(topic)
        base_name = f"podcast_{safe_topic}_{timestamp}"

        script_path = PODCAST_DIR / f"{base_name}.txt"
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(script)

        result = {
            "topic": topic,
            "script": script,
            "script_path": str(script_path),
            "speakers": [speaker_a, speaker_b],
        }

        if create_audio:
            try:
                audio_path = PODCAST_DIR / f"{base_name}.mp3"
                audio_provider, audio_warning = self._generate_conversation_audio(
                    script=script,
                    audio_path=str(audio_path),
                    speaker_a=speaker_a,
                    speaker_b=speaker_b,
                )
                result["audio_path"] = str(audio_path)
                result["audio_provider"] = audio_provider
                if audio_warning:
                    result["audio_warning"] = audio_warning
            except Exception as e:
                result["audio_error"] = f"Audio generation failed: {str(e)}"

        return result

    def _build_context(self, topic: str) -> str:
        """Collect relevant content snippets from vector store."""
        try:
            query_embedding = self.rag._embed(topic)
            results = self.rag.collection.query(
                query_embeddings=[query_embedding],
                n_results=12,
                include=["documents"],
            )
            docs = results.get("documents", [[]])[0]
        except Exception:
            all_docs = self.rag.collection.get(include=["documents"])
            docs = all_docs.get("documents", [])[:12]

        snippets = []
        for doc in docs:
            if doc and doc.strip():
                snippets.append(doc[:1200])
        return "\n\n".join(snippets)[:9000]

    def _generate_script(self, topic: str, context: str, speaker_a: str, speaker_b: str) -> str:
        """Generate a dialog script with named speakers."""
        context_len = len(context)
        line_count = max(12, min(40, context_len // 350))
        if line_count % 2 != 0:
            line_count += 1

        prompt = f"""Create a podcast dialogue based only on the context below.

Topic: {topic}

Context:
{context}

Requirements:
- Format strictly as alternating lines using only:
  {speaker_a}: <line>
  {speaker_b}: <line>
- Create around {line_count} total lines.
- Keep it natural and conversational.
- Include practical details, facts, and examples from context.
- Do not add markdown, headings, or narration.
"""
        response = self.rag._generate_text(prompt) or ""
        return response.strip()

    def _parse_script_lines(self, script: str) -> List[Tuple[str, str]]:
        """Parse script into (speaker, text) lines."""
        lines = [line.strip() for line in script.splitlines() if line.strip()]
        parsed: List[Tuple[str, str]] = []
        for line in lines:
            if ":" in line:
                speaker, text = line.split(":", 1)
                speaker = speaker.strip()
                text = text.strip()
                if speaker and text:
                    parsed.append((speaker, text))
        return parsed

    def _generate_conversation_audio(self, script: str, audio_path: str, speaker_a: str, speaker_b: str) -> Tuple[str, Optional[str]]:
        """Generate one conversation MP3 using different voice profiles per speaker."""
        lines = self._parse_script_lines(script)
        if not lines:
            raise ValueError("Script has no valid speaker lines")

        provider = "elevenlabs" if self._can_use_elevenlabs() else "gtts_fallback"
        warning: Optional[str] = None

        with tempfile.TemporaryDirectory(prefix="podcast_tts_", dir=str(PODCAST_DIR)) as tmp_dir:
            temp_files: List[str] = []
            for idx, (speaker, text) in enumerate(lines):
                out_path = os.path.join(tmp_dir, f"seg_{idx:04d}.mp3")
                if provider == "elevenlabs":
                    try:
                        voice_id = self.elevenlabs_male_voice_id if speaker == speaker_a else self.elevenlabs_female_voice_id
                        audio_bytes = self._synthesize_with_elevenlabs(text=text, voice_id=voice_id)
                        with open(out_path, "wb") as f:
                            f.write(audio_bytes)
                    except Exception as e:
                        # Fall back gracefully if ElevenLabs fails (e.g., SSL chain issues).
                        provider = "gtts_fallback"
                        warning = f"ElevenLabs failed, used gTTS fallback: {str(e)}"
                        profile = {"lang": "en", "tld": "co.uk"} if speaker == speaker_a else {"lang": "en", "tld": "com.au"}
                        gTTS(text=text, lang=profile["lang"], tld=profile["tld"]).save(out_path)
                else:
                    # Fallback when ElevenLabs isn't configured or failed.
                    profile = {"lang": "en", "tld": "co.uk"} if speaker == speaker_a else {"lang": "en", "tld": "com.au"}
                    gTTS(text=text, lang=profile["lang"], tld=profile["tld"]).save(out_path)
                temp_files.append(out_path)

            # Use pydub to properly concatenate MP3 segments into a single valid file
            combined = AudioSegment.empty()
            pause = AudioSegment.silent(duration=400)  # 400ms pause between lines
            for idx, segment_path in enumerate(temp_files):
                segment = AudioSegment.from_mp3(segment_path)
                if idx > 0:
                    combined += pause
                combined += segment

            combined.export(audio_path, format="mp3", bitrate="128k")
        return provider, warning

    def _can_use_elevenlabs(self) -> bool:
        return bool(self.elevenlabs_api_key and self.elevenlabs_male_voice_id and self.elevenlabs_female_voice_id)

    def _synthesize_with_elevenlabs(self, text: str, voice_id: str) -> bytes:
        """Call ElevenLabs TTS API and return MP3 bytes."""
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        payload = {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.45,
                "similarity_boost": 0.8,
            },
        }
        req = urllib.request.Request(
            url=url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "xi-api-key": self.elevenlabs_api_key,
                "Accept": "audio/mpeg",
            },
            method="POST",
        )
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        try:
            with urllib.request.urlopen(req, timeout=60, context=ssl_context) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"ElevenLabs HTTP {e.code}: {body[:200]}")

    def _safe_filename(self, value: str) -> str:
        """Sanitize topic for filenames."""
        cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip())
        return cleaned[:50].strip("_") or "topic"
