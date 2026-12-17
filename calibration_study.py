"""Fit the local correction on three 384px images and test three unseen shapes."""
from pathlib import Path
import json,sys,tempfile
from runtime import run_worker
from installer import MEDIA
from observations import initial,calibrate,errors

def study(model):
    train=[]
    pairs=[]
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for i,(width,height) in enumerate([(384,384)]*3+[(320,512),(512,512),(320,320)]):
            prompt="a watercolor of a lighthouse in a storm"
            cmd=[MEDIA/"Scripts/python.exe","-I",Path(__file__).with_name("media.py"),
                "Image",model,prompt,Path(tmp)/f"{i}.png","--width",str(width),"--height",str(height),"--seed",str(20+i)]
            data=json.loads(run_worker(cmd,"Image").strip().splitlines()[-1])
            assert data["policy"]=="offload"
            measured=max(x[1] for x in data["phase_elapsed_s_peak_allocated_MiB"].values())
            base=initial("Image","offload",width,height)
            adjusted=calibrate(base,train)
            rows.append(dict(width=width,height=height,seed=20+i,training=i<3,
                             observed=measured,prior=base,calibrated=adjusted))
            if i<3: train.append((base,measured))
            else: pairs.append((adjusted,measured))
    print(json.dumps(dict(rows=rows,prior=errors([(r["prior"],r["observed"]) for r in rows[3:]]),
        calibrated=errors(pairs)),indent=2))

if __name__=="__main__": study(sys.argv[1])
