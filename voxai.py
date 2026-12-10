# VoxAI - Modern Graphical Voice & Text Assistant using Qwen 2.5 + Ollama
import json
import queue
import re
import shutil
import socket
import subprocess
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox
import urllib.error
import urllib.request

import speech_recognition as sr

MODEL = "qwen2.5:1.5b"
OLLAMA_BASE_URL = "http://localhost:11434"


def clean_ai_text(text):
    """Remove LaTeX delimiters and raw markup symbols so text reads naturally."""
    text = re.sub(r"\\[\(\)\[\]]", "", text)             # remove \( \) \[ \]
    text = text.replace("$$", "").replace("$", "")        # remove $ math wrappers
    text = re.sub(r"\^(\d+)", r" to the power \1", text)  # 1^3 -> 1 to the power 3
    text = text.replace("\\", "")                         # remove any remaining backslashes
    return text.strip()


class SpeechEngine:
    """Bulletproof Windows TTS worker using native System.Speech (never stalls)."""

    def __init__(self):
        self.queue = queue.Queue()
        self.muted = False
        self._current_proc = None
        self.worker = threading.Thread(target=self._run, daemon=True)
        self.worker.start()

    def _clean_text(self, text):
        text = re.sub(r"```[\s\S]*?```", " Code snippet provided in chat. ", text)
        text = clean_ai_text(text)
        text = re.sub(r"[`*_#>-]", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _speak_windows(self, cleaned_text):
        safe_text = cleaned_text.replace("'", "''")
        ps_command = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Rate = 1; "
            f"$s.Speak('{safe_text}')"
        )
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self._current_proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-Command", ps_command],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        self._current_proc.wait()
        self._current_proc = None

    def _run(self):
        while True:
            text = self.queue.get()
            if text is None:
                break
            if not self.muted:
                cleaned = self._clean_text(text)
                if cleaned:
                    try:
                        self._speak_windows(cleaned)
                    except Exception:
                        pass
            self.queue.task_done()

    def speak(self, text):
        if not self.muted:
            self.queue.put(text)

    def clear_pending(self):
        while not self.queue.empty():
            try:
                self.queue.get_nowait()
                self.queue.task_done()
            except queue.Empty:
                break
        if self._current_proc and self._current_proc.poll() is None:
            try:
                self._current_proc.terminate()
            except Exception:
                pass


def listen():
    """Listen to the microphone with safe timeouts and convert speech to text."""
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.8

    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.4)
        audio = recognizer.listen(source, timeout=6, phrase_time_limit=15)

    try:
        return recognizer.recognize_google(audio)
    except sr.UnknownValueError:
        return None
    except sr.RequestError as exc:
        raise RuntimeError("Speech recognition service unavailable. Check internet.") from exc


def check_ollama_status():
    """Verify Ollama CLI is installed and the local API server is reachable."""
    if shutil.which("ollama") is None:
        return False, "Ollama is not installed or not in PATH."

    try:
        with urllib.request.urlopen(f"{OLLAMA_BASE_URL}/api/tags", timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", [])]
            if not any(MODEL in m for m in models):
                return False, f"Model '{MODEL}' not found. Run: ollama pull {MODEL}"
            return True, "Connected"
    except Exception:
        return False, "Ollama server is not running. Start it with: ollama serve"


def _sanitize_reply(text):
    """Strip accidental sign-offs, prompt echoes, and raw LaTeX delimiters."""
    for marker in ("Sincerely,", "Best regards,", "[Your Name]", "Reply with a", "Be sure to provide"):
        if marker in text:
            text = text.split(marker)[0].strip()
    text = re.sub(r"\\[\(\)\[\]]", "", text)
    text = text.replace("$$", "").replace("$", "").replace("\\", "")
    return text.strip() or "Hello! How can I help you today?"


def ask_ollama(messages, model=MODEL):
    """Send conversation history to Ollama Chat API."""
    system_prompt = (
        "You are VoxAI, a helpful desktop AI assistant created by Aarya Jain. "
        "Give clear, accurate, and concise answers in plain text without LaTeX math symbols."
    )

    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "stream": False,
        "options": {
            "temperature": 0.3,
            "num_predict": 350,
            "repeat_penalty": 1.15,
        },
    }

    req = urllib.request.Request(
        f"{OLLAMA_BASE_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
        answer = result.get("message", {}).get("content", "").strip()
        if not answer:
            raise RuntimeError("Ollama returned an empty response.")
        return _sanitize_reply(answer)
    except (urllib.error.URLError, socket.timeout) as exc:
        raise RuntimeError("Cannot reach Ollama (timeout or server stopped).") from exc


class VoxAIApp:
    BG_DARK = "#0b1120"
    BG_HEADER = "#111827"
    BG_SURFACE = "#1e293b"
    BG_INPUT = "#162033"
    ACCENT_BLUE = "#3b82f6"
    ACCENT_BLUE_HOVER = "#2563eb"
    ACCENT_TEAL = "#10b981"
    ACCENT_RED = "#ef4444"
    USER_BUBBLE = "#1d4ed8"
    AI_BUBBLE = "#1e293b"
    TEXT_PRIMARY = "#f8fafc"
    TEXT_SECONDARY = "#94a3b8"
    BORDER_COLOR = "#334155"

    def __init__(self, root):
        self.root = root
        self.root.title("VoxAI • Local Voice & Text Assistant")
        self.root.geometry("900x700")
        self.root.minsize(680, 520)
        self.root.configure(bg=self.BG_DARK)

        self.tts = SpeechEngine()
        self.listening = False
        self.busy = False
        self.history = []

        self._build_header()
        self._build_chat_area()
        self._build_input_bar()
        self._build_status_bar()

        self.add_system_notice("Welcome to VoxAI! Type below or click Speak to talk.")
        self.entry.focus_set()

    def _build_header(self):
        header = tk.Frame(self.root, bg=self.BG_HEADER, padx=22, pady=14)
        header.pack(fill="x")

        tk.Label(
            header,
            text="VoxAI",
            font=("Segoe UI", 20, "bold"),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_HEADER,
        ).pack(side="left")

        right = tk.Frame(header, bg=self.BG_HEADER)
        right.pack(side="right")

        self.mute_btn = tk.Button(
            right,
            text="🔊 Voice: ON",
            command=self.toggle_mute,
            font=("Segoe UI", 9, "bold"),
            bg=self.BG_SURFACE,
            fg=self.TEXT_PRIMARY,
            activebackground=self.BORDER_COLOR,
            activeforeground=self.TEXT_PRIMARY,
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.mute_btn.pack(side="left", padx=(0, 8))

        self.clear_btn = tk.Button(
            right,
            text="🗑 Clear",
            command=self.clear_chat,
            font=("Segoe UI", 9, "bold"),
            bg=self.BG_SURFACE,
            fg=self.TEXT_SECONDARY,
            activebackground=self.BORDER_COLOR,
            activeforeground=self.TEXT_PRIMARY,
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self.clear_btn.pack(side="left")

        tk.Frame(self.root, bg=self.BORDER_COLOR, height=1).pack(fill="x")

    def _build_chat_area(self):
        container = tk.Frame(self.root, bg=self.BG_DARK)
        container.pack(fill="both", expand=True, padx=16, pady=(12, 8))

        self.canvas = tk.Canvas(container, bg=self.BG_DARK, highlightthickness=0, bd=0)
        self.scrollbar = tk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        self.messages_frame = tk.Frame(self.canvas, bg=self.BG_DARK)

        self.messages_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.messages_frame, anchor="nw")
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.canvas.bind_all(
            "<MouseWheel>",
            lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
        )

    def _build_input_bar(self):
        outer = tk.Frame(self.root, bg=self.BG_DARK, padx=18, pady=6)
        outer.pack(fill="x")

        input_box = tk.Frame(
            outer,
            bg=self.BG_INPUT,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
        )
        input_box.pack(fill="x")

        self.entry = tk.Entry(
            input_box,
            font=("Segoe UI", 11),
            bg=self.BG_INPUT,
            fg=self.TEXT_PRIMARY,
            insertbackground=self.TEXT_PRIMARY,
            relief="flat",
        )
        self.entry.pack(side="left", fill="x", expand=True, ipady=12, padx=(14, 8))
        self.entry.bind("<Return>", lambda event: self.send_text())

        self.mic_button = tk.Button(
            input_box,
            text="🎤 Speak",
            command=self.start_listening,
            font=("Segoe UI", 10, "bold"),
            bg=self.ACCENT_TEAL,
            fg="#ffffff",
            activebackground="#059669",
            activeforeground="#ffffff",
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
        )
        self.mic_button.pack(side="right", padx=(4, 8), pady=6)

        self.send_button = tk.Button(
            input_box,
            text="Send ➤",
            command=self.send_text,
            font=("Segoe UI", 10, "bold"),
            bg=self.ACCENT_BLUE,
            fg="#ffffff",
            activebackground=self.ACCENT_BLUE_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            padx=16,
            pady=8,
            cursor="hand2",
        )
        self.send_button.pack(side="right", padx=(4, 4), pady=6)

    def _build_status_bar(self):
        bar = tk.Frame(self.root, bg=self.BG_DARK, padx=20, pady=6)
        bar.pack(fill="x")

        self.status_dot = tk.Label(
            bar,
            text="●",
            font=("Segoe UI", 9),
            fg=self.ACCENT_TEAL,
            bg=self.BG_DARK,
        )
        self.status_dot.pack(side="left")

        self.status = tk.Label(
            bar,
            text="Ready",
            font=("Segoe UI", 9),
            fg=self.TEXT_SECONDARY,
            bg=self.BG_DARK,
        )
        self.status.pack(side="left", padx=(6, 0))

    def _scroll_to_bottom(self):
        self.root.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def add_system_notice(self, text, is_error=False):
        row = tk.Frame(self.messages_frame, bg=self.BG_DARK)
        row.pack(fill="x", pady=6)
        color = self.ACCENT_RED if is_error else self.TEXT_SECONDARY
        tk.Label(
            row,
            text=text,
            font=("Segoe UI", 9, "italic"),
            fg=color,
            bg=self.BG_DARK,
            wraplength=760,
        ).pack(anchor="center")
        self._scroll_to_bottom()

    def add_bubble(self, sender, text):
        row = tk.Frame(self.messages_frame, bg=self.BG_DARK)
        row.pack(fill="x", pady=6, padx=6)

        is_user = sender == "user"
        bubble_bg = self.USER_BUBBLE if is_user else self.AI_BUBBLE
        anchor_side = "e" if is_user else "w"
        sender_label = "You" if is_user else "VoxAI"
        timestamp = datetime.now().strftime("%I:%M %p")

        wrapper = tk.Frame(row, bg=self.BG_DARK)
        wrapper.pack(anchor=anchor_side)

        tk.Label(
            wrapper,
            text=f"{sender_label} • {timestamp}",
            font=("Segoe UI", 8),
            fg=self.TEXT_SECONDARY,
            bg=self.BG_DARK,
        ).pack(anchor=anchor_side, padx=4, pady=(0, 2))

        bubble = tk.Frame(
            wrapper,
            bg=bubble_bg,
            padx=14,
            pady=10,
            highlightbackground="#2563eb" if is_user else self.BORDER_COLOR,
            highlightthickness=1,
        )
        bubble.pack(anchor=anchor_side)

        tk.Label(
            bubble,
            text=text,
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=bubble_bg,
            justify="left",
            wraplength=560,
        ).pack(anchor="w")

        self._scroll_to_bottom()

    def toggle_mute(self):
        self.tts.muted = not self.tts.muted
        if self.tts.muted:
            self.tts.clear_pending()
            self.mute_btn.config(text="🔇 Voice: OFF", fg=self.TEXT_SECONDARY)
        else:
            self.mute_btn.config(text="🔊 Voice: ON", fg=self.TEXT_PRIMARY)

    def clear_chat(self):
        if self.busy:
            return
        self.history.clear()
        for widget in self.messages_frame.winfo_children():
            widget.destroy()
        self.add_system_notice("Conversation cleared.")

    def set_status(self, message, color=None):
        self.status.config(text=message)
        self.status_dot.config(fg=color or self.ACCENT_TEAL)

    def set_busy(self, value, status_text="Thinking...", dot_color="#f59e0b"):
        self.busy = value
        state = tk.DISABLED if value else tk.NORMAL
        self.send_button.config(state=state)
        self.mic_button.config(state=state)
        self.entry.config(state=state)
        if value:
            self.set_status(status_text, dot_color)
        else:
            self.set_status("Ready", self.ACCENT_TEAL)
            self.entry.focus_set()

    def send_text(self):
        if self.busy:
            return
        prompt = self.entry.get().strip()
        if not prompt:
            return
        self.entry.delete(0, tk.END)
        self.process_prompt(prompt)

    def process_prompt(self, prompt):
        self.add_bubble("user", prompt)
        self.history.append({"role": "user", "content": prompt})
        if len(self.history) > 10:
            self.history = self.history[-10:]

        self.set_busy(True, "VoxAI is thinking...", "#f59e0b")
        threading.Thread(
            target=self._fetch_ai_response,
            args=(list(self.history),),
            daemon=True,
        ).start()

    def _fetch_ai_response(self, messages_snapshot):
        try:
            response = ask_ollama(messages_snapshot)
            self.root.after(0, self._on_ai_response, response)
        except Exception as error:
            self.root.after(0, self._on_ai_error, str(error))

    def _on_ai_response(self, response):
        self.history.append({"role": "assistant", "content": response})
        self.add_bubble("ai", response)
        self.set_busy(False)
        self.tts.speak(response)

    def _on_ai_error(self, error):
        if self.history and self.history[-1]["role"] == "user":
            self.history.pop()
        self.add_system_notice(f"Error: {error}", is_error=True)
        self.set_busy(False)

    def start_listening(self):
        if self.busy or self.listening:
            return
        self.listening = True
        self.mic_button.config(bg=self.ACCENT_RED, text="● Listening...")
        self.set_busy(True, "Listening... Speak into your microphone", self.ACCENT_RED)
        threading.Thread(target=self._capture_voice, daemon=True).start()

    def _capture_voice(self):
        try:
            query = listen()
            if query:
                self.root.after(0, self._on_voice_success, query)
            else:
                self.root.after(0, self._on_voice_error, "Couldn't catch that. Try speaking again.")
        except sr.WaitTimeoutError:
            self.root.after(0, self._on_voice_error, "No speech detected (timed out).")
        except Exception as error:
            self.root.after(0, self._on_voice_error, str(error))

    def _on_voice_success(self, query):
        self.listening = False
        self.mic_button.config(bg=self.ACCENT_TEAL, text="🎤 Speak")
        self.set_busy(False)
        self.process_prompt(query)

    def _on_voice_error(self, error):
        self.listening = False
        self.mic_button.config(bg=self.ACCENT_TEAL, text="🎤 Speak")
        self.add_system_notice(error, is_error=True)
        self.set_busy(False)


if __name__ == "__main__":
    ok, status_msg = check_ollama_status()
    if not ok:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("VoxAI Startup Check", status_msg)
        root.destroy()
    else:
        root = tk.Tk()
        app = VoxAIApp(root)
        root.mainloop()