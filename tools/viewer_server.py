"""
A tiny, single-instance localhost HTTP server used to host the bundled PDF.js
viewer for the interactive "Edit PDF" tool.

Streamlit cannot reliably serve a multi-file JS app (viewer.html + its relative
build/ assets) through its own static serving, so we serve the bundled
``vendor/pdfjs`` directory ourselves on an ephemeral localhost port and embed
``web/viewer.html`` in an iframe. Editing and saving happen entirely in the
browser — the PDF never leaves the machine.
"""

import functools
import http.server
import mimetypes
import os
import socketserver
import threading

# Ensure correct content types regardless of the host's registry settings.
mimetypes.add_type("application/pdf", ".pdf")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("text/html", ".html")

_lock = threading.Lock()
_server = None  # type: socketserver.BaseServer | None
_port = None    # type: int | None


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler that doesn't spam the console with logs."""

    def log_message(self, *args, **kwargs):  # noqa: D401
        pass

    def guess_type(self, path):
        # mimetypes (configured above) takes precedence over the registry.
        ctype = mimetypes.guess_type(path)[0]
        return ctype or super().guess_type(path)


def start_viewer_server(root_dir: str) -> int:
    """
    Start (once) a threaded HTTP server rooted at ``root_dir`` and return its
    port. Subsequent calls return the already-running server's port.
    """
    global _server, _port

    with _lock:
        if _server is not None:
            return _port

        if not os.path.isdir(root_dir):
            raise FileNotFoundError(f"PDF.js assets not found at: {root_dir}")

        handler = functools.partial(_QuietHandler, directory=root_dir)
        # Port 0 → OS assigns a free ephemeral port. Bound to localhost only.
        httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        httpd.daemon_threads = True
        _port = httpd.server_address[1]
        _server = httpd

        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return _port
