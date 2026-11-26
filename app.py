"""Run the resume builder on your own computer."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from agent import ModelError, draft, interview, required_text, use_live_model
from documents import DEFAULT_TEMPLATE, MAX_DRAFT, export_docx, export_pdf, extract_resume, select_template

ROOT = Path(__file__).resolve().parent / "static"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
MAX_UPLOAD = 5 * 1024 * 1024


class ResumeServer(BaseHTTPRequestHandler):
    def send_content(self, status, mime_type, data, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, data, status=200):
        self.send_content(status, "application/json; charset=utf-8", json.dumps(data).encode())

    def local_request(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts or (origin and origin not in {f"http://{host}" for host in hosts}):
            self.send_json({"error": "Open the app directly at its local address."}, 403)
            return False
        return True

    def do_GET(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path == "/api/config":
            self.send_json({"live_ai": use_live_model()})
        elif path in STATIC:
            name, mime_type = STATIC[path]
            self.send_content(200, mime_type, (ROOT / name).read_bytes())
        else:
            self.send_json({"error": "Page not found."}, 404)

    def do_POST(self):
        if not self.local_request():
            return
        url = urlsplit(self.path)
        try:
            if url.path == "/api/import":
                extension = parse_qs(url.query).get("extension", [""])[0]
                self.send_json({"text": extract_resume(extension, self.read_body(MAX_UPLOAD))})
                return
            if url.path not in {"/api/interview", "/api/draft", "/api/export"}:
                self.send_json({"error": "Page not found."}, 404)
                return
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a JSON request.")
            try:
                body = json.loads(self.read_body(300_000))
            except (json.JSONDecodeError, UnicodeDecodeError) as error:
                raise ValueError("Invalid request data.") from error
            if not isinstance(body, dict):
                raise ValueError("Invalid request data.")

            if url.path in {"/api/interview", "/api/draft"}:
                if use_live_model() and body.get("consent") is not True:
                    raise ValueError("Confirm that you want to send your inputs to OpenAI.")
                response = {"questions": interview(body)} if url.path == "/api/interview" else draft(body)
                self.send_json(response)
            else:
                self.export(body)
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)
        except ModelError as error:
            self.send_json({"error": str(error)}, 502)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self.send_json({"error": "Something went wrong on the server. Please try again."}, 500)

    def read_body(self, limit):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Invalid request size.") from None
        if not 0 < length <= limit:
            raise ValueError("The input is empty or exceeds the supported size.")
        return self.rfile.read(length)

    def export(self, body):
        content = required_text(body, "draft", 20, MAX_DRAFT)
        template = select_template(body.get("template", DEFAULT_TEMPLATE), body.get("accent", "default"))
        filename = re.sub(r"[^A-Za-z0-9]+", "_", content.splitlines()[0]).strip("_")[:55] or "Resume"
        if body.get("format") == "docx":
            mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            self.send_content(200, mime_type, export_docx(content, template), f"{filename}.docx")
        elif body.get("format") == "pdf":
            self.send_content(200, "application/pdf", export_pdf(content, template), f"{filename}.pdf")
        else:
            raise ValueError("Choose Word or PDF.")

    def log_message(self, format, *args):
        # Requests can contain candidate data. Keep the local console free of request logs.
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), ResumeServer) as server:
        print(f"Resume Builder is running at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
