"""Local preview of a rendered site on 127.0.0.1 and a free port (never 0.0.0.0).
Serves only files inside site_dir (http.server with a fixed directory), no listings
outside it, no symlink following beyond what site_files already refuses."""
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "127.0.0.1"


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()


class PreviewServer:
    def __init__(self, site_dir):
        self.dir = Path(site_dir).resolve()
        if not (self.dir / "index.html").is_file():
            raise FileNotFoundError(f"no index.html in {self.dir}")
        handler = functools.partial(_Quiet, directory=str(self.dir))
        self.httpd = ThreadingHTTPServer((HOST, 0), handler)  # port 0 = free port
        self.port = self.httpd.server_address[1]
        self.url = f"http://{HOST}:{self.port}/"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True,
                                       name=f"site-preview-{self.port}")

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def start_preview(site_dir):
    return PreviewServer(site_dir).start()
