from collections import deque
from datetime import datetime

# Create a limited-size log queue
MAX_LOGS = 100
rag_logs = deque(maxlen=MAX_LOGS)

def log_rag_operation(message, level="INFO"):
    """
    Log RAG operations for frontend display.
    
    Args:
        message: The log message
        level: Log level (INFO, WARNING, ERROR)
    """
    try:
        # Ensure message is a string
        if not isinstance(message, str):
            message = str(message)
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = {
            "timestamp": timestamp,
            "level": str(level),  # Ensure level is a string
            "message": message
        }
        
        # Add to queue and print to console
        rag_logs.append(log_entry)
        print(f"[{timestamp}] [{level}] {message}")
    except Exception as e:
        # Fallback logging if something goes wrong
        print(f"Error logging message: {e}")
        # Try to add a sanitized entry
        try:
            rag_logs.append({
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "level": "ERROR",
                "message": f"Error logging message: {str(e)}"
            })
        except:
            pass  # Last resort if even the error logging fails

def get_logs(limit=None):
    """
    Get the recent logs.
    
    Args:
        limit: Optional limit on number of logs to return
        
    Returns:
        List of log entries
    """
    logs_list = list(rag_logs)
    
    # Debug each log entry
    for i, log in enumerate(logs_list):
        try:
            # Try to JSON serialize each entry
            import json
            json.dumps(log)
        except TypeError as e:
            print(f"Found non-serializable log at index {i}: {str(e)}")
            print(f"Log entry keys: {log.keys()}")
            # Replace problematic entry
            logs_list[i] = {
                "timestamp": str(log.get("timestamp", "")),
                "level": "ERROR",
                "message": "Non-serializable log entry detected"
            }
    
    if limit and limit > 0:
        logs_list = logs_list[-limit:]
        
    return logs_list

def clear_logs():
    """Clear all logs from storage."""
    global rag_logs
    rag_logs.clear()
    print("📝 All logs cleared")