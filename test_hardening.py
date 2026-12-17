"""Defensive regression checks. No external network or models required."""
import hashlib,http.client,tempfile,threading,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import api,installer

class SecurityTests(unittest.TestCase):
    def test_dependency_manifest(self):
        specs=Path(installer.__file__).with_name("media-lock.txt").read_text().splitlines()
        self.assertTrue(specs)
        names=set()
        for line in specs:
            name=line.split("==")[0]
            self.assertNotIn(name,names)
            names.add(name)
            self.assertRegex(line,r"^[a-zA-Z0-9_.-]+==[0-9a-zA-Z.+-]+( --hash=sha256:[0-9a-f]{64})+$")
        self.assertIn("opencv-python-headless",names)

    def reject_archive(self,*entries):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"input.zip"
            with zipfile.ZipFile(path,"w") as z:
                for entry in entries: z.writestr(entry,"test")
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                installer.fetch(("",digest),Path(tmp),lambda _:None,path)
            self.assertEqual(list(Path(tmp).iterdir()),[path])

    def test_windows_reserved_paths(self):
        for name in ("CON.txt","lpt1","name.","file:other","item ","bad/inner","..","package.zip"):
            with self.subTest(name=name): self.reject_archive(name)
    def test_case_collision(self):
        self.reject_archive("Readme","README")
    def test_link(self):
        link=zipfile.ZipInfo("link")
        link.external_attr=0o120777<<16
        self.reject_archive(link)

    def request(self,headers,body=b'{"prompt":"test"}',length=None):
        with api.HTTPServer(("127.0.0.1",0),api.Handler) as server, patch.object(api,"chat") as chat:
            server.auth=b"Bearer test"
            server.model="unused"
            server.timeout=3
            thread=threading.Thread(target=server.handle_request)
            thread.start()
            conn=http.client.HTTPConnection(*server.server_address,timeout=4)
            try:
                conn.putrequest("POST","/chat")
                conn.putheader("Authorization","Bearer test")
                conn.putheader("Content-Length",length or str(len(body)))
                for key,value in headers: conn.putheader(key,value)
                conn.endheaders(body)
                response=conn.getresponse()
                response.read()
                chat.assert_not_called()
                return response.status
            finally:
                conn.close()
                thread.join(4)
    def test_browser_request(self):
        for header in [("Origin",""),("Sec-Fetch-Site","cross-site")]:
            self.assertEqual(self.request([header]),403)
    def test_duplicate_auth(self):
        self.assertEqual(self.request([("Authorization","Bearer test")]),401)
    def test_body_framing(self):
        self.assertEqual(self.request([("Transfer-Encoding","")]),400)
        self.assertEqual(self.request([("Content-Length","17")]),400)
    def test_json_encoding(self):
        for body in (b'{"prompt":"a","prompt":"b"}',br'{"prompt":"\udfff"}',
                     '{"prompt":"hello"}'.encode('utf-16')):
            self.assertEqual(self.request([],body),400)
    def test_length_format(self):
        for length in ("+17","1_7"):
            self.assertEqual(self.request([],length=length),400)

    def test_native_integrity(self):
        from native_pins import PINS
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            pins={"core.dll":hashlib.sha256(b"verified").hexdigest()}
            with patch.dict(PINS,{"trial":pins}):
                with self.assertRaises(ValueError): installer.verify_native(folder,"trial")
                dll=folder/"core.dll"
                dll.write_bytes(b"verified")
                installer.verify_native(folder,"trial")
                dll.write_bytes(b"modified")
                with self.assertRaises(ValueError): installer.verify_native(folder,"trial")
                dll.write_bytes(b"verified")
                (folder/"extra.DLL").touch()
                with self.assertRaises(ValueError): installer.verify_native(folder,"trial")

    def test_backend_environment(self):
        with patch.dict(installer.os.environ,{"GGML_BACKEND_PATH":"external"}):
            self.assertNotIn("GGML_BACKEND_PATH",installer.native_env())
            self.assertIn("GGML_BACKEND_PATH",installer.os.environ)

    def test_linked_model_root(self):
        import library,stat
        from types import SimpleNamespace
        linked=SimpleNamespace(st_mode=stat.S_IFDIR,st_file_attributes=1024)
        def check(path):
            if path==Path("root"): return linked
            raise FileNotFoundError()
        with patch.object(Path,"lstat",check):
            with self.assertRaisesRegex(ValueError,"link"):
                library.safe(Path("root"),"model.gguf")

    def test_archive_download_limit(self):
        import io
        for headers in ({"Content-Length":"9"},{}):
            response=io.BytesIO(b"oversized")
            response.headers=headers
            with tempfile.TemporaryDirectory() as tmp, patch("installer.archive_limit",return_value=8), \
                    patch("installer.urllib.request.urlopen",return_value=response):
                with self.assertRaisesRegex(ValueError,"exceeds budget"):
                    installer.fetch(installer.UV,Path(tmp),lambda _:None)
                self.assertEqual((Path(tmp)/"package.zip").stat().st_size,0)

    def test_fresh_windows_trust(self):
        import ssl
        ctx=installer.tls_context()
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.verify_mode,ssl.CERT_REQUIRED)
        self.assertGreater(ctx.cert_store_stats()["x509_ca"],0)
