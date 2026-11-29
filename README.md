# Simple AI Assistant

A minimal terminal chat assistant powered by a locally running Ollama model.
It uses only the Python standard library, so no pip installs are required.

## Requirements

- Python 3.9 or newer
- [Ollama](https://ollama.com/) installed and running

## Setup

1. Download the model once:

   ```powershell
   ollama pull llama3.2
   ```

2. Optional: copy `.env.example` to `.env` and edit the values to change the
   model or Ollama address. Defaults are `llama3.2` and `http://localhost:11434`.

   ```powershell
   Copy-Item .env.example .env
   ```

## Run

```powershell
python assistant.py
```

Then type messages at the `You:` prompt. Available commands:

- `exit` or `quit` — end the session
- `clear` — reset the conversation history

## Notes

If Ollama is not running, start it with:

```powershell
ollama serve
```

Conversation history is kept in memory for the current session only and is
sent with each request so the assistant remembers earlier messages.
