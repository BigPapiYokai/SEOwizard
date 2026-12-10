"""SEOwizard desktop/portable launcher.

Starts the FastAPI server on a free localhost port, waits until it answers,
then opens the dashboard in the default browser. Works from source and when
frozen by PyInstaller into the desktop (onefile) or portable (onedir) builds.
"""

import argparse
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn


def find_free_port(start: int = 8000, attempts: int = 25) -> int:
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free port found near 8000")


def wait_for_server(port: int, retries: int = 60) -> None:
    for _ in range(retries):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError("Server failed to start")


def main() -> None:
    parser = argparse.ArgumentParser(description="SEOwizard launcher")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser")
    args = parser.parse_args()

    try:
        from app.main import app
    except Exception as exc:  # pragma: no cover
        print(f"Failed to import app: {exc}")
        sys.exit(1)

    try:
        port = find_free_port(args.port)
    except RuntimeError as exc:
        print(str(exc))
        sys.exit(1)

    def run() -> None:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")

    thread = threading.Thread(target=run, daemon=True, name="seowizard-server")
    thread.start()

    try:
        wait_for_server(port)
    except RuntimeError as exc:
        print(str(exc))
        sys.exit(1)

    url = f"http://127.0.0.1:{port}/"
    print(f"SEOwizard running at {url}  (close this window / end the process to stop)")
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Exiting...")
        sys.exit(0)


if __name__ == "__main__":
    main()
