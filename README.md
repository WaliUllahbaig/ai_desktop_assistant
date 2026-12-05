# AI Desktop Assistant :::::::::

A fully local, offline AI chat app for Windows, written in Python.
It runs the **Qwen3‑4B** language model on your own computer: no internet
connection or API key is needed once the model is downloaded.

## Features

- Chat with a local model, with replies streaming in as they are written
- **Normal** and **Thinking** modes. In Thinking mode the model reasons first,
  and its reasoning is shown in a separate panel.
- Chat history saved on your computer (SQLite), with a sidebar to reopen chats
- Markdown rendering (headings, lists, tables, code)
- Packaged as a Windows installer that includes the model

## Technology

| Part | Used |
|---|---|
| Language | Python 3.11 |
| GUI | PySide6 (Qt 6) |
| Model runtime | llama-cpp-python (GGUF models, runs on the CPU) |
| Model | [Qwen/Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF), Q4_K_M (~2.5 GB) |
| Storage | SQLite |
| Packaging | PyInstaller + Inno Setup 6 |

## Setup

```bash
conda create -n ai_desktop python=3.11
conda activate ai_desktop
pip install -r requirements-dev.txt
```

`llama-cpp-python` may need to compile on install. If that fails, install the
"Desktop development with C++" workload from Visual Studio Build Tools and
try again.

## Download the model

```bash
python download_and_test_model.py
```

This downloads `Qwen3-4B-Q4_K_M.gguf` into `models/` and asks it a test
question in both modes. The model name is set in `core/config.py`.

## Run

```bash
python app.py
```

Click **Load Model**, type a question, and press **Send**.

## Tests

```bash
pytest            # fast tests; a fake model is used, no download needed
pytest -m model   # also test the real model in models/ (slow)
```

## Build the Windows installer

Requires [Inno Setup 6](https://jrsoftware.org/isinfo.php) and the model in `models/`.

```bash
python build.py             # dist/ folder + installer/Output/AI_Desktop_Assistant_Setup.exe
python build.py --exe-only  # only the PyInstaller folder in dist/
```

## Where things are stored

| | Running from source | Installed app |
|---|---|---|
| Model | `models/` | `<install folder>\models` |
| Chat history | `data/chat_history.db` | `%APPDATA%\AI Desktop Assistant\chat_history.db` |

Uninstalling leaves the chat history in place.

## Project layout

```
app.py                  entry point
ui/main_window.py       window, conversation display, background threads
ui/styles.py            dark theme
ai/llm_service.py       loads the model, builds prompts, streams replies
ai/thinking.py          splits <think> reasoning from the answer
ai/database.py          SQLite storage for chats and messages
core/chat_manager.py    tracks the current chat
core/config.py          app name, version, model name
core/paths.py           where the model and data live
tests/                  pytest suite
build.py                builds the exe and installer
installer/installer.iss Inno Setup script
```

## Planned

- Document question-answering (RAG) with local embeddings

## License

Apache 2.0. See [LICENSE](LICENSE).
