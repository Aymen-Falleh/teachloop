"""Stand-in for llama-server: answers with its version id after a short delay."""

import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

port, version, delay = int(sys.argv[1]), sys.argv[2], float(sys.argv[3])


class Handler(BaseHTTPRequestHandler):
    def reply(self, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self) -> bool:
        if self.headers["Authorization"] == f"Bearer {os.environ['LLAMA_API_KEY']}":
            return True
        self.send_error(401)
        return False

    def do_GET(self):
        if self.path != "/health":
            if not self.allowed():
                return
            time.sleep(delay)
        self.reply(version.encode())

    def do_POST(self):
        if not self.allowed():
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = body["messages"][-1]["content"]
        rules = body["messages"][0]["content"].count("\n- ")
        if text == "crash":
            # Promise more than is sent, then hang up in the middle of the answer.
            self.send_response(200)
            self.send_header("Content-Length", "10000")
            self.end_headers()
            self.wfile.write(b'data: {"choices":[{"delta":{"content":"half"}}]}\n\n')
            return
        tokens = [f"v{version} ", f"rules={rules} ", text]
        lines = [{"choices": [{"delta": {"role": "assistant", "content": None}}]}]
        lines += [{"choices": [{"delta": {"content": token}}]} for token in tokens]
        stream = "".join(f"data: {json.dumps(line)}\n\n" for line in lines)
        self.reply((stream + "data: [DONE]\n\n").encode())

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
