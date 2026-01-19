# Development Guide

## Setup

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Environment**
   Copy `.env.example` to `.env` and fill in keys.

## Running the System

### Start Main Loop
The system runs in a single process. Just execute:
```bash
python -m src.core.loop
```

## Testing
Run unit tests:
```bash
pytest
```

## Contribution
- Follow strict typing (mypy).
- Use `PathGuard` for all file IO.
- Update `system/persona.md` via Change Request only.
- **LangGraph**: The core logic is in `src/core/planner.py`.
- **Tasks**: Tasks are managed in `state.json` via LLM tools.
