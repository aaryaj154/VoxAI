
# 🎙️ VoxAI — Offline Desktop Voice Assistant

A local desktop voice assistant built with **Python, Tkinter, and Ollama** that runs completely offline on your machine. VoxAI allows users to interact through voice, receive AI-generated responses, and listen to replies without relying on external APIs.

## 🚀 Features

- 🔒 **100% Offline & Private** — Powered locally by Ollama (`qwen2.5:1.5b`) with no API keys or internet-based AI services required.
- 🖥️ **Desktop GUI** — Clean and user-friendly Tkinter interface instead of terminal-based interaction.
- 🗣️ **Voice-to-Voice Chat** — Captures speech using `SpeechRecognition` and reads responses aloud using `pyttsx3`.
- ✨ **Clean TTS Output** — Removes Markdown formatting symbols before speaking for smoother audio playback.
- 🤖 **Local AI Responses** — Generates responses using the locally running Qwen 2.5 model.

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Tkinter | Desktop graphical interface |
| Ollama | Local LLM execution |
| Qwen 2.5 (1.5B) | AI language model |
| SpeechRecognition | Speech-to-text conversion |
| PyAudio | Microphone input |
| pyttsx3 | Text-to-speech conversion |

## 📂 Project Structure

```text
VoxAI/
│
├── voxai.py      # Main GUI and voice assistant logic
└── README.md     # Project documentation
```

## ⚙️ Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/aaryaj154/VoxAI.git
cd VoxAI
```

### 2. Install Ollama

Download and install Ollama from:

https://ollama.com/

### 3. Download the AI Model

Make sure Ollama is running, then execute:

```bash
ollama pull qwen2.5:1.5b
```

### 4. Install Python Dependencies

```bash
pip install ollama SpeechRecognition pyttsx3 pyaudio
```

**Note for Windows users:** If PyAudio fails to install directly, try:

```bash
pip install pipwin
pipwin install pyaudio
```

### 5. Run VoxAI

```bash
python voxai.py
```

## 🧠 How It Works

1. The user speaks into the microphone through the Tkinter interface.
2. `SpeechRecognition` captures the voice input and converts it into text.
3. The text is sent to the locally running Qwen 2.5 model through Ollama.
4. The AI generates a response, which is displayed in the desktop chat window.
5. VoxAI cleans the response by removing Markdown formatting symbols.
6. `pyttsx3` converts the generated response into speech and plays it aloud.

## 💡 Future Improvements

- 💾 Save chat history between sessions.
- 🔄 Add a dropdown menu to switch between different Ollama models.
- 🎯 Implement custom wake-word detection for hands-free activation.
- 🎨 Improve the graphical interface with additional customization options.

## 👩‍💻 Author

**Aarya Jain**

- GitHub: [@aaryaj154](https://github.com/aaryaj154)
- Project: [VoxAI Repository](https://github.com/aaryaj154/VoxAI)

---

⭐ If you find this project interesting, consider giving the repository a star!
