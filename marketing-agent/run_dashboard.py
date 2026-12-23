"""Launch the Instagram Marketing Agent local web dashboard."""

from __future__ import annotations

import socket
import threading
import webbrowser

import uvicorn

HOST = "127.0.0.1"
PORT = 8000
URL = f"http://{HOST}:{PORT}"


def _is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.8)
        return sock.connect_ex((host, port)) == 0


def _open_browser() -> None:
    webbrowser.open(URL)


if __name__ == "__main__":
    if _is_port_in_use(HOST, PORT):
        print(f"Dashboard is already running at {URL}. Opening browser...")
        _open_browser()
    else:
        threading.Timer(1.2, _open_browser).start()
        uvicorn.run("app.web:app", host=HOST, port=PORT, reload=False)
