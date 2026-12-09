"""Launch the local HTML interface for fixed-origin displacement estimation."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import BoundedSemaphore, Timer
from urllib.parse import urlsplit
import webbrowser

try:
    from workbench import DEFAULTS, LABELS, PARAMETERS, run_configuration
except ModuleNotFoundError as error:
    if error.name in ("numpy", "scipy"):
        sys.exit("Install the numerical dependencies first: python -m pip install numpy==2.3.5 scipy==1.17.0")
    raise

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
ASSETS = {
    "/": (WEB / "index.html", "text/html"), "/style.css": (WEB / "style.css", "text/css"),
    "/app.js": (WEB / "app.js", "text/javascript"),
    "/grouping/": (HERE.parent / "grouping" / "index.html", "text/html"),
}
for name in ("estimation.py", "analyze.py", "fit_crw_wavelength.py", "workbench.py", "run.py", "serve.py"):
    ASSETS["/source/" + name] = (HERE / name, "text/plain")
MAX_INPUT = 8 * 1024 * 1024
FIT_SLOT = BoundedSemaphore(1)


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data, kind="application/json"):
        if kind == "application/json":
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def local_request(self):
        host = self.headers.get("Host", "")
        port = self.server.server_port
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if host not in allowed or (origin is not None and origin != "http://" + host):
            self.reply(403, {"error": "Open the localhost address printed by the launcher."})
            return False
        return True

    def do_GET(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path == "/api/example":
            self.reply(200, dict(observations=json.loads((HERE / "observations.json").read_text(encoding="utf-8")),
                                 defaults=DEFAULTS, labels=LABELS, parameters=PARAMETERS))
        elif path in ASSETS:
            file, kind = ASSETS[path]
            self.reply(200, file.read_bytes(), kind)
        else:
            self.reply(404, {"error": "Unknown resource."})

    def do_POST(self):
        if not self.local_request():
            return
        if urlsplit(self.path).path != "/api/fit":
            return self.reply(404, {"error": "Unknown endpoint."})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Send the observations and settings as JSON."})
        try:
            size = int(self.headers.get("Content-Length", ""))
            if not 0 < size <= MAX_INPUT:
                return self.reply(413, {"error": "Choose an observations JSON under 8 MiB."})
            payload = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeError):
            return self.reply(400, {"error": "Could not read the JSON request."})
        if not FIT_SLOT.acquire(blocking=False):
            return self.reply(409, {"error": "A fit is running. Wait for it to finish, then run again."})
        try:
            self.reply(200, run_configuration(payload))
        except (ValueError, ArithmeticError) as err:
            self.reply(422, {"error": str(err)})
        finally:
            FIT_SLOT.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="Local port (default 8765, or 0 for an available port).")
    parser.add_argument("--no-browser", action="store_true", help="Print the address without opening the browser.")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Choose a port between 0 and 65535.")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as error:
        parser.exit(1, f"{error}. Try running again with --port 0.\n")
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Displacement model estimator: {url}\nPress Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        Timer(0.2, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
