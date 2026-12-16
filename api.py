"""Optional single-model loopback API. Set LVA_TOKEN before starting."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os, secrets, sys
from runtime import chat

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        self.connection.settimeout(10)
        if self.path!="/chat" or self.headers.get("Origin"):
            return self.send_error(403)
        if not secrets.compare_digest(self.headers.get("Authorization","").encode(),self.server.auth):
            return self.send_error(401)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=16384: raise ValueError()
            prompt=json.loads(self.rfile.read(n))["prompt"]
            if not isinstance(prompt,str) or not prompt.strip(): raise ValueError()
        except (ValueError,TypeError,KeyError): return self.send_error(400)
        try: data=json.dumps(chat(self.server.model,prompt)).encode()
        except Exception: return self.send_error(503)
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(data)

if __name__=="__main__":
    token=os.environ.pop("LVA_TOKEN","")
    if len(token)<32: sys.exit("Use a random LVA_TOKEN of at least 32 characters")
    with HTTPServer(("127.0.0.1",8787),Handler) as server:
        server.auth=("Bearer "+token).encode()
        server.model=sys.argv[1]
        server.serve_forever()
