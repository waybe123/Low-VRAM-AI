from pathlib import Path
import hashlib,tempfile,unittest,zipfile
from unittest.mock import patch
from subprocess import CompletedProcess
from installer import fetch
from runtime import layers_for,_generate,metadata
from benchmark import frontier

class SetupTests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            archive=folder/"test.zip"
            with zipfile.ZipFile(archive,"w") as z: z.writestr("../escape","wrong")
            with self.assertRaisesRegex(ValueError,"checksum"):
                fetch(("","invalid"),folder,print,archive)
            with self.assertRaisesRegex(ValueError,"layout"):
                fetch(("",hashlib.sha256(archive.read_bytes()).hexdigest()),folder,print,archive)

    def test_budget(self):
        cfg=dict(weights=2048,kv=256,layers=31)
        self.assertEqual([layers_for(cfg,v) for v in (1000,2432,6000)],[0,16,32])

    @patch("installer.verify_native")
    def test_retry(self,verify):
        cfg=dict(weights=2048,kv=256,layers=31,context=512)
        with tempfile.TemporaryDirectory() as tmp:
            gpu=Path(tmp)
            (gpu/"llama-completion.exe").touch()
            with patch("installer.CUDA",gpu),patch("runtime.plan",return_value=cfg),patch(
                "runtime.hardware",return_value={"free":6000}),patch("subprocess.run",
                side_effect=[CompletedProcess([],1,"","CUDA out of memory"),
                             CompletedProcess([],0,"answer","")]) as run:
                result=_generate(__file__,"hello",128,"auto")
                self.assertEqual(result["backend"],"cpu")
                self.assertTrue(result["recovery"])
                self.assertEqual(run.call_count,2)
                self.assertNotIn("--no-repack",run.call_args_list[0].args[0])
                self.assertIn("--no-repack",run.call_args_list[1].args[0])
                self.assertEqual([c.args[1] for c in verify.call_args_list],["cuda","cpu"])

    def test_frontier(self):
        def row(t,g):
            return dict(wall_s=t,peak=dict(device_used_MiB=g,process_tree_rss_MiB=1))
        self.assertEqual(frontier([row(1,3),row(2,1),row(2,4)]),[0,1])

    def test_corrupt_metadata(self):
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"bad.gguf"
            for data in (b"GGUF",b"html",struct.pack("<4sIQQQ",b"GGUF",3,0,1,2**50)):
                f.write_bytes(data)
                with self.assertRaises(ValueError): metadata(f)

    def test_metadata_array(self):
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"mini.gguf"
            f.write_bytes(struct.pack("<4sIQQ",b"GGUF",3,0,2)+
                struct.pack("<Q1sIIQQ2s",1,b"x",9,8,1,2,b"ok")+
                struct.pack("<Q1sII",1,b"y",4,32))
            self.assertEqual(metadata(f),{"y":32})

    def test_cuda_failure_protocol(self):
        import runtime
        from contextlib import nullcontext
        oom=CompletedProcess([],42,"",'{"error":"cuda_oom"}')
        ok=CompletedProcess([],0,"success","")
        unrelated=CompletedProcess([],1,"","host out of memory")
        cmd=["worker","--limit-mib","1800"]
        with patch("runtime.reservation",nullcontext),patch("subprocess.run",side_effect=[oom,ok]) as run:
            self.assertEqual(runtime.run_worker(cmd,"Image"),"success")
            self.assertEqual([x.args[0] for x in run.call_args_list],
                [cmd+["--policy","offload"],cmd+["--policy","sequential"]])
        for result,task,count in [(unrelated,"Image",1),(oom,"Chat",1),(oom,"Image",2)]:
            with patch("runtime.reservation",nullcontext),patch("subprocess.run",return_value=result) as run:
                with self.assertRaises(RuntimeError): runtime.run_worker(cmd,task)
                self.assertEqual(run.call_count,count)

    def test_starter_cache_integrity(self):
        import installer
        with tempfile.TemporaryDirectory() as tmp,patch("urllib.request.urlopen") as network:
            target=Path(tmp)/installer.STARTER
            target.write_bytes(b"not a model")
            with self.assertRaisesRegex(ValueError,"checksum"): installer.starter(tmp)
            self.assertEqual(target.read_bytes(),b"not a model")
            network.assert_not_called()
