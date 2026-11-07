"""Live call, lecture, and meeting transcriber with real-time rolling notes.

Captures system audio (Zoom, Teams, Meet) and/or microphone via PipeWire,
transcribes in rolling 60-second chunks using faster-whisper, and streams
structured notes into Obsidian, plain text (.txt), or custom paths.

Supports three lenses:
- 'school': Lecture notes, concept flashcards (#flashcards), teacher expectations, assignments.
- 'work': Meeting overview, decisions log, action items + assignees into task store.
- 'manager': 1-on-1 notes, worker availability, reliability observations, pairing rules.

Classification uses the assistant's shared decision interface and configured Router.
New decision points use the normal LLM/rule path until benchmark eligibility is established.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal

import numpy as np

LOG = logging.getLogger(__name__)


def get_default_pipewire_target(source_type: Literal["speaker", "mic", "both"] = "speaker") -> str:
    """Detect default PipeWire sink monitor or source name using pactl."""
    try:
        if source_type in {"speaker", "both"}:
            res = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True, check=True)
            sink = res.stdout.strip()
            if not sink:
                raise RuntimeError("No default PipeWire sink is configured")
            return f"{sink}.monitor"
        else:
            res = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True, check=True)
            if not res.stdout.strip():
                raise RuntimeError("No default PipeWire microphone is configured")
            return res.stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError("Could not discover the selected PipeWire audio source") from exc


class DualRouteClassifier:
    """Classifies spoken segments through either Herald /v1/decide or LLM route."""

    def __init__(self, herald_url: str = "", api_key: str = ""):
        try:
            from .node_link import load_router_key
            load_router_key()
        except Exception:
            pass
        from .settings import settings
        from herald.client import RouterClient
        self.herald_url = (herald_url or settings.herald_url).rstrip("/")
        self.client = RouterClient(self.herald_url, timeout=20.0,
                                   **({"api_key": api_key} if api_key else {}))

    def classify_segment(self, text: str, lens: str) -> dict[str, Any]:
        """Triage if text contains an action item, definition, or management observation."""
        if len(text.strip()) < 15:
            return {"type": "dialogue"}

        questions = {}
        if lens == "school":
            questions["is_definition"] = {
                "type": "choice",
                "prompt": "Does this text define or explain a core philosophical/academic concept?",
                "criteria": {"yes": "defines term or theory", "no": "general banter or logistics"}
            }
            questions["is_assignment"] = {
                "type": "choice",
                "prompt": "Does this text mention homework, readings, or an upcoming due date?",
                "criteria": {"yes": "mentions homework or exam", "no": "no assignment mentioned"}
            }
        elif lens == "manager":
            questions["is_availability"] = {
                "type": "choice",
                "prompt": "Does this text mention employee availability, days off, or shift schedule?",
                "criteria": {"yes": "availability or schedule change", "no": "general conversation"}
            }
            questions["is_observation"] = {
                "type": "choice",
                "prompt": "Does this text discuss employee work habits, reliability, or performance?",
                "criteria": {"yes": "work habit or reliability note", "no": "neutral comment"}
            }
        else:  # work
            questions["is_action_item"] = {
                "type": "choice",
                "prompt": "Does this text contain an action item, commitment, or agreed task?",
                "criteria": {"yes": "action item with owner/deadline", "no": "general discussion"}
            }
            questions["is_decision"] = {
                "type": "choice",
                "prompt": "Does this text state an agreed decision or consensus?",
                "criteria": {"yes": "decision reached", "no": "discussion/options only"}
            }

        from . import decision_interface as di
        point = di.DecisionPoint(
            "transcription_triage",
            {name: di.Question("noul", question["prompt"]) for name, question in questions.items()},
            lambda answers: ({name: answer.value for name, answer in answers.items()}
                             if all(answer.confident for answer in answers.values()) else None),
        )
        def llm():
            from .settings import settings
            prompt = ("Classify this transcript excerpt. Return only a JSON object with boolean values "
                      f"for these questions: {json.dumps(questions)}\nExcerpt: {text}")
            result = self.client.chat_scoped_full(
                prompt, project=settings.herald_project, part=settings.herald_part, model="fast")
            values = json.loads(result["content"])
            if not isinstance(values, dict) or any(type(values.get(key)) is not bool for key in questions):
                raise ValueError("Invalid transcript classification")
            return {key: values[key] for key in questions}
        result = di.run(point, text, llm=llm, rule=lambda: self._classify_rules(text, lens))
        return {**(result.value or {}), "route": result.route}

    def _classify_rules(self, text: str, lens: str) -> dict[str, Any]:
        res = {"route": "rule_fallback"}
        t_low = text.lower()
        if lens == "school":
            res["is_definition"] = any(w in t_low for w in ["defined as", "means", "refers to", "concept of"])
            res["is_assignment"] = any(w in t_low for w in ["homework", "due", "quiz", "exam", "assignment", "read chapter"])
        elif lens == "manager":
            res["is_availability"] = any(w in t_low for w in ["can't work", "available", "schedule", "shift", "day off", "cover for"])
            res["is_observation"] = any(w in t_low for w in ["late", "great job", "reliable", "struggles with", "trained in"])
        else:
            res["is_action_item"] = any(w in t_low for w in ["will do", "action item", "take a look at", "follow up", "assign to", "by tomorrow", "by friday"])
            res["is_decision"] = any(w in t_low for w in ["we agreed", "let's go with", "decided to", "consensus"])
        return res


class LiveSessionTranscriber:
    def __init__(
        self,
        title: str,
        lens: Literal["school", "work", "manager"] = "school",
        output_path: Path | None = None,
        chunk_seconds: int = 60,
        model_size: str = "base.en",
        source: Literal["speaker", "mic"] = "speaker"
    ):
        if lens not in {"school", "work", "manager"}:
            raise ValueError("Choose a supported transcription lens")
        if source not in {"speaker", "mic"}:
            raise ValueError("Choose speaker or mic capture")
        self.source = source
        self.title = title
        self.lens = lens
        self.chunk_seconds = max(15, min(chunk_seconds, 300))
        self.model_size = model_size
        self.output_path = output_path or self._default_output_path()
        self.classifier = DualRouteClassifier()

        self._running = False
        self._record_process: subprocess.Popen | None = None
        self._transcribe_thread: threading.Thread | None = None
        self._whisper_model = None
        self._closed = False

        self.segments: list[dict[str, Any]] = []
        self.action_items: list[str] = []
        self.flashcards: list[tuple[str, str]] = []
        self.start_time = datetime.now()

    def _default_output_path(self) -> Path:
        date_str = datetime.now().strftime("%Y-%m-%d")
        clean_title = re.sub(r"[^\w\- ]", "", self.title).strip() or "Session"
        from .settings import settings
        try:
            config = json.loads((settings.user_settings_file.parent / "study-config.json").read_text())
        except (OSError, ValueError):
            config = {}
        vault = config.get("vault") if isinstance(config, dict) else None
        base = Path(vault).expanduser() / "Session Notes" if vault else settings.user_data_dir / "transcripts"
        folder = base / self.lens
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{date_str} {clean_title}.md"

    def _load_model(self):
        # Herald Router is the primary transcription engine (zero client install needed).
        # Local faster-whisper is an optional fallback if installed.
        self._use_herald = True
        try:
            if callable(getattr(self.classifier.client, "transcribe_audio", None)) and self.classifier.client.is_alive():
                sys.stderr.write("Using transcription through the configured Herald SDK.\n")
                return
        except Exception:
            pass

        try:
            from faster_whisper import WhisperModel
            sys.stderr.write(f"Herald unavailable; falling back to local faster-whisper ({self.model_size})...\n")
            self._whisper_model = WhisperModel(self.model_size, device="cpu", compute_type="int8", cpu_threads=4)
            self._use_herald = False
        except ImportError as exc:
            raise RuntimeError("No transcription engine is available. Connect a compatible Herald SDK/Router or install faster-whisper.") from exc

    def _init_file(self):
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        if self.output_path.suffix.lower() == ".txt":
            header = f"=== {self.title} ({self.lens.upper()} SESSION) ===\nStarted: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}\n\n--- LIVE TRANSCRIPT ---\n"
        else:
            header = (
                f"---\n"
                f"type: session-notes\n"
                f"lens: {self.lens}\n"
                f"date: {self.start_time.strftime('%Y-%m-%d')}\n"
                f"title: \"{self.title}\"\n"
                f"tags: [{self.lens}, meeting, live-transcript]\n"
                f"---\n\n"
                f"# {self.title}\n\n"
                f"*Session started: {self.start_time.strftime('%Y-%m-%d %H:%M')} | Lens: `{self.lens}`*\n\n"
                f"## Live Notes & Transcript\n\n"
            )
        self.output_path.write_text(header, encoding="utf-8")
        sys.stderr.write(f"Recording to: {self.output_path}\n")

    def _append_to_file(self, time_label: str, text: str, meta: dict[str, Any]):
        line = f"**[{time_label}]** {text}\n\n"
        if meta.get("is_assignment"):
            line += f"> ⚠️ **Assignment/Due Date Flagged:** {text}\n\n"
            self.action_items.append(f"Assignment ({time_label}): {text}")
        elif meta.get("is_action_item"):
            line += f"> 🎯 **Action Item:** {text}\n\n"
            self.action_items.append(f"Action ({time_label}): {text}")
        elif meta.get("is_availability"):
            line += f"> 📅 **Availability Update:** {text}\n\n"
            self.action_items.append(f"Availability ({time_label}): {text}")
        elif meta.get("is_observation"):
            line += f"> 👤 **Worker Observation:** {text}\n\n"
            self.action_items.append(f"Observation ({time_label}): {text}")

        with open(self.output_path, "a", encoding="utf-8") as f:
            f.write(line)

    def start(self):
        if not sys.platform.startswith("linux"):
            raise RuntimeError("Live capture currently requires Linux PipeWire")
        target_sink = get_default_pipewire_target(self.source)
        self._init_file()
        self._load_model()
        self._running = True

        cmd = [
            "pw-record",
            "--raw",
            "--rate=16000",
            "--channels=1",
            "--format=s16",
            f"--target={target_sink}",
            "-"
        ]
        sys.stderr.write(f"Starting PipeWire capture on {target_sink}...\n")
        try:
            self._record_process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            self._running = False
            raise

        self._transcribe_thread = threading.Thread(target=self._process_stream, daemon=True)
        self._transcribe_thread.start()

    def _process_stream(self):
        try:
            bytes_per_chunk = self.chunk_seconds * 16000 * 2  # 16kHz, 16-bit = 2 bytes per sample
            accumulated = b""
            total_seconds = 0

            while self._running and self._record_process and self._record_process.poll() is None:
                chunk = self._record_process.stdout.read(6400)  # read 0.2s bursts
                if not chunk:
                    break
                accumulated += chunk

                if len(accumulated) >= bytes_per_chunk:
                    audio_bytes = accumulated[:bytes_per_chunk]
                    accumulated = accumulated[bytes_per_chunk:]

                    t_start = total_seconds
                    t_end = total_seconds + self.chunk_seconds
                    total_seconds = t_end

                    self._transcribe_chunk(audio_bytes, t_start, t_end)

            # Transcribe remaining tail audio on exit
            if accumulated and len(accumulated) >= 16000 * 2 * 2:  # at least 2 seconds
                tail_secs = len(accumulated) / (16000 * 2)
                self._transcribe_chunk(accumulated, total_seconds, total_seconds + tail_secs)
        finally:
            self._running = False

    def _transcribe_chunk(self, raw_pcm: bytes, start_sec: float, end_sec: float):
        import wave, io
        # Prepare valid WAV in-memory
        wav_buf = io.BytesIO()
        with wave.open(wav_buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(raw_pcm)
        wav_bytes = wav_buf.getvalue()

        text = ""
        if getattr(self, "_use_herald", True):
            try:
                transcribe = getattr(self.classifier.client, "transcribe_audio", None)
                if callable(transcribe):
                    result = transcribe(wav_bytes, filename="chunk.wav", timeout=20.0)
                    text = str(result.get("text") or "").strip()
            except Exception as exc:
                LOG.debug("Herald transcription unavailable: %s", type(exc).__name__)

        if not text and getattr(self, "_whisper_model", None) is not None:
            samples = np.frombuffer(raw_pcm, dtype=np.int16).astype(np.float32) / 32768.0
            try:
                segments, _ = self._whisper_model.transcribe(samples, beam_size=3, vad_filter=False, language="en")
                text = " ".join(s.text.strip() for s in segments).strip()
            except Exception as exc:
                sys.stderr.write(f"Local whisper error: {exc}\n")

        if not text:
            return

        m_s, s_s = divmod(int(start_sec), 60)
        m_e, s_e = divmod(int(end_sec), 60)
        time_label = f"{m_s:02d}:{s_s:02d} - {m_e:02d}:{s_e:02d}"

        meta = self.classifier.classify_segment(text, self.lens)
        self.segments.append({"start": start_sec, "end": end_sec, "text": text, "meta": meta})
        self._append_to_file(time_label, text, meta)
        sys.stdout.write(f"[{time_label}] {text}\n")
        sys.stdout.flush()

    def stop(self):
        if self._closed:
            return
        self._running = False
        if self._record_process:
            self._record_process.terminate()
            try:
                self._record_process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self._record_process.kill()
        if self._transcribe_thread:
            self._transcribe_thread.join(timeout=30)
            if self._transcribe_thread.is_alive():
                raise TimeoutError("Transcription is still finishing; summary has not been finalized")

        self._finalize_summary()
        self._closed = True
        sys.stderr.write(f"\nSession finished. Saved to {self.output_path}\n")

    def _finalize_summary(self):
        if not self.segments:
            return

        end_time = datetime.now()
        duration = end_time - self.start_time
        mins, secs = divmod(int(duration.total_seconds()), 60)

        summary_block = (
            f"\n---\n\n## 📋 Session Summary\n"
            f"* **Total Duration:** {mins}m {secs}s\n"
            f"* **Total Dialogue Segments:** {len(self.segments)}\n"
        )
        if self.action_items:
            summary_block += f"\n### Key Flags & Action Items ({len(self.action_items)}):\n"
            for item in self.action_items:
                summary_block += f"* {item}\n"

        with open(self.output_path, "a", encoding="utf-8") as f:
            f.write(summary_block + "\n")


def main():
    parser = argparse.ArgumentParser(description="Live Call & Meeting Transcriber for Ultimate Assistant")
    parser.add_argument("title", nargs="?", default="General Session", help="Session or course title")
    parser.add_argument("--lens", choices=["school", "work", "manager"], default="school", help="Context lens")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Explicit output file (.md or .txt)")
    parser.add_argument("--source", choices=["speaker", "mic"], default="speaker", help="Audio source to record")
    parser.add_argument("--chunk", type=int, default=60, help="Rolling chunk interval in seconds (default: 60)")
    args = parser.parse_args()

    session = LiveSessionTranscriber(title=args.title, lens=args.lens, output_path=args.output, chunk_seconds=args.chunk, source=args.source)

    def handle_sig(sig, frame):
        sys.stderr.write("\nStopping session...\n")
        session.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_sig)
    signal.signal(signal.SIGTERM, handle_sig)

    session.start()
    sys.stderr.write("Listening and transcribing live. Press Ctrl+C to stop.\n")
    try:
        while session._running:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        session.stop()


if __name__ == "__main__":
    main()
