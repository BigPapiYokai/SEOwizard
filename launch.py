import threading
import time
import webbrowser
import uvicorn
import sys
from pathlib import Path

def run_server():
    """Start uvicorn server in the background."""
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="error")

def wait_for_server(max_retries=40):
    """Wait until server is responding on port 8000."""
    import urllib.request
    for _ in range(max_retries):
        try:
            urllib.request.urlopen("http://127.0.0.1:8000/", timeout=1)
            return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError("Server failed to start")

def main():
    # Start server in background thread
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    # Wait for server to be ready
    try:
        wait_for_server()
    except RuntimeError as e:
        print(f"Server startup failed: {e}")
        sys.exit(1)
    
    # Open browser
    webbrowser.open("http://127.0.0.1:8000/")
    
    # Keep main thread alive so EXE doesn't exit immediately
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Exiting...")
        sys.exit(0)

if __name__ == "__main__":
    main()