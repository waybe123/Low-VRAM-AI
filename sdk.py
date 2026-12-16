"""Install the wheel before importing low_vram_ai."""
import subprocess
from pathlib import Path
from .runtime import hardware, plan, budget, chat, speak, tune, reservation
from .installer import MEDIA, install, starter
from .benchmark import measure, frontier

def media(task,model,prompt,output,*,source=None,reference=None):
    """Run the per-user CUDA backend with local weights."""
    if task not in ("Image","Remix","Rank","Vision","Transcribe","Video","Animate"):
        raise ValueError("Unknown media task")
    if not (MEDIA/"ready").exists(): raise RuntimeError("Install Media first")
    cmd=[MEDIA/"Scripts/python.exe","-I",Path(__file__).with_name("media.py"),
         task,str(model),prompt,str(output),"--steps","2" if task in ("Video","Animate") else "12"]
    if source: cmd.extend(["--input",str(source)])
    if reference: cmd.extend(["--reference",str(reference)])
    with reservation():
        result=subprocess.run(cmd,capture_output=True,text=True,creationflags=0x08000000)
    if result.returncode: raise RuntimeError(result.stderr[-900:])
    return result.stdout
