"""Private, serialized conversion worker for generated DOCX files."""
import os
import signal
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory


def convert(data):
    with TemporaryDirectory() as work:
        root = Path(work)
        (root/"input.docx").write_bytes(data)
        proc = subprocess.Popen([
            "soffice","-env:UserInstallation="+(root/"profile").as_uri(),
            "--headless","--norestore","--convert-to","pdf","--outdir",work,"input.docx"
        ],cwd=work,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        try:
            proc.wait(timeout=45)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL)
            proc.wait()
            raise
        pdf = root/"input.pdf"
        if proc.returncode or pdf.stat().st_size>24*1024**2:
            raise ValueError()
        return pdf.read_bytes()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = self.headers.get("Content-Length","")
        if self.path!="/convert" or not size.isdigit() or len(size)>8 or not 0<int(size)<=8388608:
            return self.send_error(400)
        self.connection.settimeout(60)
        try:
            data = convert(self.rfile.read(int(size)))
        except (OSError,ValueError,subprocess.TimeoutExpired):
            return self.send_error(422)
        self.send_response(200)
        self.send_header("Content-Type","application/pdf")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__=="__main__":
    HTTPServer((os.getenv("BIND","0.0.0.0"),8200),Handler).serve_forever()
