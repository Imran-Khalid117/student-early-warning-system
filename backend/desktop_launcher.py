"""Standalone Windows Portable Launcher for AcademyXAI Student Early Warning System.

Developed by Tahir Mehmood.

When packaged with PyInstaller, this launcher runs on any Windows 10/11 machine
without requiring Python, Node.js, or any external coding environment.
"""

import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from app.config import BASE_DIR
from app.main import app


def find_available_port(preferred: int = 8010, max_tries: int = 40) -> int:
    for port in range(preferred, preferred + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def open_browser_when_ready(url: str) -> None:
    health_url = f"{url}/api/health"
    for _ in range(40):
        try:
            with urllib.request.urlopen(health_url, timeout=1) as resp:
                if resp.status == 200:
                    webbrowser.open(url)
                    return
        except Exception:
            time.sleep(0.25)


def main() -> None:
    try:
        port = find_available_port(8010)
        url = f"http://127.0.0.1:{port}"
        print("=" * 72)
        print("  AcademyXAI - Explainable GenAI Student Early Warning System")
        print("  Developed by Tahir Mehmood")
        print("=" * 72)
        print(f"  Web App URL : {url}")
        print(f"  Database    : {BASE_DIR / 'ews.db'}")
        print("  Keep this window open while using the application.")
        print("  Press CTRL+C to shut down cleanly.")
        print("=" * 72)

        threading.Thread(target=open_browser_when_ready, args=(url,), daemon=True).start()

        uvicorn.run(
            app,
            host="127.0.0.1",
            port=port,
            log_level="info",
        )
    except KeyboardInterrupt:
        print("\nShutting down AcademyXAI...")
    except Exception as exc:
        print(f"\n[ERROR] Failed to start AcademyXAI: {exc}", file=sys.stderr)
        input("Press Enter to exit...")
        sys.exit(1)


if __name__ == "__main__":
    main()
