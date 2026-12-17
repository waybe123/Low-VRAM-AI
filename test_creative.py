import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess
from contextlib import nullcontext
import runtime,library,observations,wan

class CreativeTests(unittest.TestCase):
    def test_lcm_components(self):
        self.assertEqual(library.components("lcm"),["sd15","lcm"])
        self.assertEqual(library.specs("lcm")["size"],2876839186)
        self.assertIn("Inpaint",library.CATALOG["sd15"]["tasks"])

    def test_motion_steps(self):
        for steps,key in ((2,"motion"),(4,"motion4")):
            self.assertIn(str(steps)+"step",library.CATALOG[key]["files"][0]["file"])
            self.assertEqual(library.components(key),["sd15",key])

    def test_lora_selection(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(library,"transfer"):
            with patch.object(library,"remaining_bytes",return_value=0):
                selection=library.acquire("lcm",folder)
            self.assertEqual(list(selection),["Image","lora"])
            self.assertEqual(Path(selection["Image"]).name,"sd15")
            self.assertTrue(selection["lora"].endswith(".safetensors"))

    def test_inpaint_retry_preserves_inputs(self):
        failure=CompletedProcess([],42,"",json.dumps({"error":"cuda_oom","peak_mib":1000}))
        cmd=["worker","--input","input.png","--mask","mask.png","--lora","style.safetensors"]
        with patch.object(runtime,"reservation",nullcontext),patch.object(runtime,"launch",
                side_effect=[failure,CompletedProcess([],0,"ok","")]) as launch:
            self.assertEqual(runtime.run_worker(cmd,"Inpaint",lambda _:None),"ok")
            self.assertEqual(launch.call_args.args[0],cmd+["--policy","sequential"])

    def test_inpaint_budget(self):
        self.assertGreater(observations.initial("Inpaint","offload"),observations.initial("Inpaint","sequential"))

    def test_wan_limits(self):
        with self.assertRaises(ValueError):
            wan.render("unused","unused","unused","text","unused",guidance=0)

    def test_resident_video_plan(self):
        self.assertEqual(runtime.video_policy(dict(free=5200,available=4200),512,320,16),"resident")
        for free,ram,w,h in [(4800,4200,512,320),(5400,6500,512,320),(5400,4500,512,512)]:
            self.assertEqual(runtime.video_policy(dict(free=free,available=ram),w,h,16),"offload")

    def test_resident_fallback(self):
        failure=CompletedProcess([],42,"",json.dumps({"error":"cuda_oom","peak_mib":5000}))
        with patch.object(runtime,"reservation",nullcontext),patch.object(runtime,"hardware",return_value={"free":5200}),patch.object(
                runtime,"launch",side_effect=[failure,CompletedProcess([],0,"ok","")]) as launch:
            self.assertEqual(runtime.run_worker(["worker"],"Video",first_policy="resident"),"ok")
            self.assertEqual([call.args[0][-1] for call in launch.call_args_list],["resident","sequential"])
