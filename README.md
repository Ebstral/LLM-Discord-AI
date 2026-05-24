# LMS-Discord-AI

Simple local AI Discord bot with GUI support, Ollama/LM Studio integration and Vision support.

<img src="GUI Interface.png" width="60%"> <img src="Discord Image Vision.png" width="40%"> 

---

## ✨ Features
- Easy GUI management
- Ollama support
- LM Studio support
- Vision/Image support
- Queue system
- Config-based settings
- VRAM & GPU monitoring
- System prompt support
- Automatic dependency installation

---

## ⚙️ Supported Backends
Currently supported:
- Ollama
- LM Studio

Switch backend inside `config.json`:

```json
"backend": "ollama"
```

---

## 🧠 Configuration
Everything is configured through `config.json`.

Example:

```json
"generation": {
  "temperature": 0.7,
  "max_tokens": 4096,
  "stream": true
}
```

You can configure:
- AI settings
- memory limits
- queue system
- Discord behaviour
- system prompt
- backend selection

No need to edit Python files anymore.

---

## 🤖 Ollama Setup
1. Install Ollama
2. Open terminal
3. Download a model:

```bash
ollama pull llama3
```

4. Run the model:

```bash
ollama run llama3
```

5. Start the bot

Default Ollama API:

```text
http://localhost:11434/v1
```

---

## 💻 LM Studio Setup
1. Open LM Studio
2. Load a model
3. Open the Local Server tab
4. Start server on port `1234`

Default API:

```text
http://127.0.0.1:1234/v1
```

---

## 🚀 Quick Start
1. Rename `config.example.json` → `config.json`
2. Paste your Discord token
3. Choose backend
4. Run:

```bash
run.bat
```

The script will automatically install dependencies and launch the GUI.

---
