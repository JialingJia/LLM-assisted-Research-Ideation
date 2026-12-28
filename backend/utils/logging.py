from collections import deque
from datetime import datetime

# Most recent operations, shown in the frontend's log panel
rag_logs = deque(maxlen=100)

def log_rag_operation(message, level="INFO"):
    """Record a RAG operation for the frontend and print it (level: INFO, WARNING, ERROR)."""
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    rag_logs.append({"timestamp": timestamp, "level": str(level), "message": str(message)})
    print(f"[{timestamp}] [{level}] {message}")

def get_logs(limit=None):
    """Return the most recent log entries, oldest first."""
    logs = list(rag_logs)
    return logs[-limit:] if limit and limit > 0 else logs

def clear_logs():
    """Clear all logs from storage."""
    rag_logs.clear()
