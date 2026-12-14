#!/usr/bin/env python3
"""The made-up outside world of the closer's brakes test: a careers site, the website's receipts and a scripted model.

Everything it receives goes to /data/requests.jsonl, one line per request, written before the answer: the count of the
applications is read there and nowhere else. It runs on a closed network, with a certificate only the test trusts.

  GET  /jobs/<mode>-<n>    the vacancy with its form; mode: ok | hang (the form is taken, the answer never comes) | slow
                           (the page is late and the fields are slow: time to stop the team in the middle) | late (the
                           form is taken, the thank-you comes after a while) | moved (redirects to another company)
  POST /apply/<mode>-<n>   an application arrives
  POST /beat/<mode>-<n>/x  the page says which field was just filled
  GET  /api/cloud-sync/apply-authorizations   the yeses given on the website (/data/web.json)
  POST */chat/completions  the scripted model: the command of /data/command.txt once, then «done»
"""
import email.parser
import email.policy
import hashlib
import json
import os
import re
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = "/data"
LOCK = threading.Lock()

FORM = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Backend Engineer</title></head><body><main>
<h1>Backend Engineer</h1><p>A made-up vacancy, used only by a test.</p><h2>Apply for this position</h2>
<form class="application" method="post" action="/apply/{job}" enctype="multipart/form-data">
<label for="fn">First name *</label><input id="fn" name="first_name" required>
<label for="ln">Last name *</label><input id="ln" name="last_name" required>
<label for="em">Email address *</label><input id="em" type="email" name="email" required>
<label for="ph">Phone *</label><input id="ph" type="tel" name="phone" required>
<label for="cv">Upload your CV *</label><input id="cv" type="file" name="cv" accept=".pdf" required>
<button type="submit">Submit application</button></form></main>
<script>
const slow = {slow};
for (const field of document.querySelectorAll('form input')) field.addEventListener('change', () => {{
  navigator.sendBeacon('/beat/{job}/' + field.name);
  const end = Date.now() + slow; while (Date.now() < end) {{}}
}});
</script></body></html>"""
THANKS = "<!doctype html><html lang=en><title>Done</title><body><h1>Thank you for applying</h1><p>We have received your application.</p></body></html>"


def note(**what):
    with LOCK, open(f"{DATA}/requests.jsonl", "a", encoding="utf-8") as log:
        log.write(json.dumps({"at": time.time(), **what}, ensure_ascii=False) + "\n")
        log.flush()
        os.fsync(log.fileno())


class Site(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def answer(self, code, body=b"", kind="text/html; charset=utf-8", **headers):
        body = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        host = self.headers.get("Host", "")
        job = re.fullmatch(r"/jobs/([a-z]+)-(\d+)", self.path)
        if self.path.startswith("/api/cloud-sync/apply-authorizations"):
            note(kind="web_sync")
            return self.answer(200, open(f"{DATA}/web.json", "rb").read(), "application/json")
        if job:
            note(kind="page", host=host, job=self.path[6:])
            if job[1] == "moved":
                return self.answer(302, Location=f"https://jobs.example.net/jobs/ok-{job[2]}")
            if job[1] == "slow":
                time.sleep(8)
            return self.answer(200, FORM.format(job=self.path[6:], slow=3000 if job[1] == "slow" else 0))
        if self.path.startswith("/thank-you/"):
            return self.answer(200, THANKS)
        return self.answer(404, "not here")

    def do_POST(self):
        host = self.headers.get("Host", "")
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path.startswith("/beat/"):
            _, _, job, field = self.path.split("/")
            note(kind="beat", host=host, job=job, field=field)
            return self.answer(204)
        if self.path.startswith("/apply/"):
            job = self.path[7:]
            head = f"Content-Type: {self.headers.get('Content-Type')}\r\n\r\n".encode()
            form = email.parser.BytesParser(policy=email.policy.default).parsebytes(head + raw)
            fields = {}
            for part in form.iter_parts():
                data = part.get_payload(decode=True) or b""
                name = part.get_param("name", header="content-disposition")
                fields[name] = ({"file": part.get_filename(), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                                if part.get_filename() else data.decode("utf-8", "replace"))
            note(kind="application", host=host, job=job, fields=fields)
            if job.startswith("hang"):
                time.sleep(600)
                return None
            if job.startswith("late"):
                time.sleep(12)
            return self.answer(303, Location=f"/thank-you/{job}")
        if self.path.endswith("/chat/completions"):
            return self.model(json.loads(raw))
        return self.answer(404, "not here")

    def model(self, asked):
        command = open(f"{DATA}/command.txt", encoding="utf-8").read().strip() if os.path.exists(f"{DATA}/command.txt") else ""
        if command:
            os.rename(f"{DATA}/command.txt", f"{DATA}/command.done")
            delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": "call_1", "type": "function", "function": {
                "name": "bash", "arguments": json.dumps({"command": command})}}]}
        else:
            delta = {"role": "assistant", "content": "done"}
        note(kind="model", model=asked.get("model"), ordered=bool(command))
        base = {"id": "x", "object": "chat.completion.chunk", "created": int(time.time()), "model": asked.get("model")}
        chunks = [{**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                  {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if command else "stop"}],
                   "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}]
        self.answer(200, "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n", "text/event-stream")


server = ThreadingHTTPServer(("0.0.0.0", 443), Site)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain("/data/tls/site.pem", "/data/tls/site.key")
server.socket = tls.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
print("listening", flush=True)
server.serve_forever()
