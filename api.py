"""Optional single-model loopback API. Set LVA_TOKEN before starting."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os, secrets, sys
from runtime import chat

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)
    def log_message(self,*args): pass
    def do_POST(self):
        self.connection.settimeout(10)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if "Transfer-Encoding" in self.headers or len(self.headers.get_all("Content-Length",[]))!=1: raise ValueError()
            if not 0<n<=16384: raise ValueError()
            body=self.rfile.read(n)
            if len(body)!=n: raise ValueError()
        except (ValueError,OSError): return self.send_error(400)
        if self.path!="/chat" or "Origin" in self.headers or "Sec-Fetch-Site" in self.headers:
            return self.send_error(403)
        if len(self.headers.get_all("Authorization",[]))!=1:
            return self.send_error(401)
        if not secrets.compare_digest(self.headers.get("Authorization","").encode(),self.server.auth):
            return self.send_error(401)
        try:
            prompt=json.loads(body)["prompt"]
            if not isinstance(prompt,str) or "\x00" in prompt or not prompt.strip(): raise ValueError()
        except (ValueError,TypeError,KeyError,RecursionError): return self.send_error(400)
        try: data=json.dumps(chat(self.server.model,prompt)).encode()
        except Exception: return self.send_error(503)
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__=="__main__":
    token=os.environ.pop("LVA_TOKEN","")
    if len(token)<32: sys.exit("Use a random LVA_TOKEN of at least 32 characters")
    with HTTPServer(("127.0.0.1",8787),Handler) as server:
        server.auth=("Bearer "+token).encode()
        server.model=sys.argv[1]
        server.serve_forever()
