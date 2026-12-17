"""Run in the installed media environment with the same arguments as media.py Video."""
import json,math,runpy,sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
import imageio.v2 as io
from diffusers.utils import export_to_video

def measure(frames,output,**opts):
    baseline=Path(output).with_suffix(".baseline.mp4")
    if baseline.exists() or Path(output).exists(): raise FileExistsError(output)
    export_to_video(frames,str(baseline),fps=opts["fps"],quality=5)
    export_to_video(frames,output,**opts)
    result={}
    for key,path in [("baseline",baseline),("current",Path(output))]:
        errors=[]
        with io.get_reader(str(path)) as clip:
            for j,frame in enumerate(clip):
                errors.append(float(np.square(frame.astype(np.float32)-np.asarray(frames[j])).mean()))
        assert len(errors)==len(frames)
        result[key]=dict(frames=len(errors),bytes=path.stat().st_size,
                         psnr_db=round(10*math.log10(255**2/np.mean(errors)),3))
    print(json.dumps(result),flush=True)

if __name__=="__main__":
    with patch("diffusers.utils.export_to_video",measure):
        runpy.run_path(str(Path(__file__).with_name("media.py")),run_name="__main__")
