# AutoAgent 🤖

> **AI-powered device automation bot** — type a task in plain English, and the bot figures out the steps and executes them on your Windows machine automatically.

---

## 📁 Project Structure

```
autoagent/
├── main.py          ← FastAPI backend + OpenAI + command executor
├── .env             ← Your OpenAI API key (keep private!)
├── start.bat        ← One-click launcher
├── static/
│   └── index.html   ← Chat UI
└── README.md
```

---

## 🚀 Setup & Run

### 1. Add your OpenAI API key

Edit `autoagent/.env`:
```
OPENAI_API_KEY=sk-your-real-key-here
```
Get a key from: https://platform.openai.com/api-keys

### 2. Launch

Double-click **`start.bat`** — or run from terminal:

```bash
cd autoagent
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Open the UI

Go to → **http://127.0.0.1:8000**

---

## 💬 Example Prompts

| Prompt | What the bot does |
|--------|------------------|
| `Install git if not installed` | Runs `winget install git` |
| `Show my disk usage` | Runs `Get-PSDrive` |
| `Create a Projects folder on my Desktop` | Runs `mkdir` command |
| `Install the requests Python library` | Runs `pip install requests` |
| `List all running processes` | Runs `Get-Process` |
| `Create a hello.py file on my Desktop` | Writes the file directly |

---

## ⚙️ How it works

```
You type a prompt
     ↓
GPT-4o generates a PLAN + list of ACTIONS (JSON)
     ↓
AutoAgent executes each action on your PC:
  - shell   → runs PowerShell commands
  - file_write → creates/edits files
  - open_url   → opens URLs in browser
  - info       → shows messages (no execution)
     ↓
Results stream back to the UI in real time
```

---

## 🔒 Security Note

This bot **executes real commands** on your machine. Only run it locally and do not expose it to the internet.
