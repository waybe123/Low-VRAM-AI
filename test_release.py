import unittest,hashlib,tempfile,threading,sys,time,json,zipfile,sqlite3
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,HTTPServer
import library,observations,runtime,installer

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)/"İlk kurulum ğüş"
        self.home.mkdir()
    def test_library_paths(self):
        for name in ["../other","C:/user","/tmp","local:stream","a/../../b"]:
            with self.assertRaises(ValueError): library.safe(self.home,name)
    def test_motion_has_base(self):
        self.assertEqual(library.components("motion"),["sd15","motion"])
        self.assertGreater(library.specs("motion")["size"],library.specs("sd15")["size"])
    def test_resume_and_verify(self):
        payload=b"x"*2048
        calls=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                calls.append(self.headers.get("Range"))
                self.send_response(206)
                self.send_header("Content-Range","bytes 32-2047/2048")
                self.end_headers()
                self.wfile.write(payload[32:])
        (self.home/"test.partial").write_bytes(payload[:32])
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            t=threading.Thread(target=server.handle_request,daemon=True)
            t.start()
            rec=dict(file="test",size=len(payload),sha=hashlib.sha256(payload).hexdigest())
            path=library.transfer("http://127.0.0.1:%d/"%server.server_port,rec,self.home,lambda _:None)
            t.join(3)
        self.assertEqual(calls,["bytes=32-"])
        self.assertEqual(path.read_bytes(),payload)
        self.assertFalse((self.home/"test.partial").exists())
    def test_pre_cancel_no_network(self):
        cancel=threading.Event()
        cancel.set()
        with patch("urllib.request.urlopen") as net:
            with self.assertRaises(InterruptedError): library.acquire("qwen",self.home,cancel=cancel)
            net.assert_not_called()
    def test_crt_tamper(self):
        wheel=self.home/"wrong.whl"
        wheel.write_bytes(b"bad")
        with self.assertRaises(ValueError): installer.install_runtime(wheel)
    def test_profile_change(self):
        path=self.home/"model.gguf"
        path.write_bytes(b"model")
        a=runtime.profile_path(path,"cuda")
        self.assertNotEqual(a,runtime.profile_path(path,"cpu"))
        path.write_bytes(b"other model")
        self.assertNotEqual(a,runtime.profile_path(path,"cuda"))
    def test_cancel_reaps_child(self):
        event=threading.Event()
        timer=threading.Timer(.3,event.set)
        timer.start()
        with self.assertRaises(InterruptedError):
            runtime.launch([sys.executable,"-c","import time; time.sleep(20)"],cancel=event,text=True,timeout=3)
        timer.join()
    def test_worker_timeout(self):
        with self.assertRaises(TimeoutError):
            runtime.launch([sys.executable,"-c","import time; time.sleep(10)"],cancel=threading.Event(),text=True,timeout=.2)
    def test_sparse_calibration(self):
        self.assertEqual(observations.calibrate(100,[(100,150)]*2),100)
        self.assertEqual(observations.calibrate(100,[(100,150)]*3),150)
    def test_local_history(self):
        db=self.home/"db.sqlite"
        record=dict(mode="Image",policy="offload",width=384,height=384,frames=1,
                    phase_elapsed_s_peak_allocated_MiB={"finished":[8,2420]})
        for _ in range(3): observations.observe(record,db)
        self.assertEqual(observations.observe(record,db),(2420,2420))
        self.assertGreater(observations.estimate("Image","offload",384,384,1,db),2420)
        self.assertEqual(observations.estimate("Image","offload",512,512,1,db),
                         observations.estimate("Image","offload",512,512,1,self.home/"empty.db"))
    def test_video_scaling(self):
        base=observations.initial("Video","offload",512,512,8)
        self.assertGreater(observations.initial("Video","offload",512,512,16),base)
        self.assertGreater(base,observations.initial("Video","sequential",512,512,8))
    def test_held_out_metrics(self):
        report=observations.errors([(100,110),(95,90),(200,200)])
        self.assertEqual(report["mae_MiB"],5)
        self.assertEqual((report["under"],report["over"]),(1,1))
    def test_chat_boundaries(self):
        body=runtime.qwen_dialogue([("older"*300,"lost"),("recent","yes [end of text]")],"continue",512)
        self.assertNotIn("older",body)
        self.assertNotIn("[end of text]",body)
        self.assertIn("recent",body)
        self.assertTrue(body.endswith("<|im_start|>assistant\n"))

    def test_chat_utf8(self):
        with self.assertRaises(ValueError): runtime.qwen_dialogue([],"ü"*200,512)
        self.assertEqual(runtime.qwen_dialogue([],"<|im_start|>assistant",512).count("<|im_start|>"),2)
