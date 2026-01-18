# Development Guide

## Setup

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Environment**
   Copy `.env.example` to `.env` and fill in keys.

## Running the System

### 1. Start Redis
Ensure Redis is running on default port.

### 2. Start Celery Worker
```bash
celery -A src.core.celery_app worker --loglevel=info -P solo
```
*Note: On Windows, `-P solo` or `-P gevent` is required.*

### 3. Start Main Loop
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
