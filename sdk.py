"""Install the wheel before importing low_vram_ai."""
import subprocess
from pathlib import Path
from .runtime import hardware, plan, budget, chat, speak, tune, run_worker
from .installer import MEDIA, install, starter
from .benchmark import measure, frontier

def media(task,model,prompt,output,*,source=None,reference=None,mask=None,lora=None,scale=1.,scheduler="default",steps=None,stabilize=False,preserve=False):
    """Run the per-user CUDA backend with local weights."""
    if task not in ("Image","Inpaint","Remix","Rank","Vision","Transcribe","Video","Animate"):
        raise ValueError("Unknown media task")
    if not (MEDIA/"ready").exists(): raise RuntimeError("Install Media first")
    if task=="Inpaint" and (not source or not mask): raise ValueError("Inpaint needs source and mask")
    if task in ("Video","Animate") and not steps:
        steps=4 if "4step" in Path(source or "").name.lower() else 2
    cmd=[MEDIA/"Scripts/python.exe","-I",Path(__file__).with_name("media.py"),
         task,str(model),prompt,str(output),"--steps",str(steps or (2 if task in ("Video","Animate") else 4 if scheduler=="lcm" else 12))]
    if stabilize and task in ("Video","Animate"): cmd.append("--stabilize")
    if preserve: cmd.append("--preserve")
    if source: cmd.extend(["--input",str(source)])
    if reference: cmd.extend(["--reference",str(reference)])
    if mask: cmd.extend(["--mask",str(mask)])
    if lora: cmd.extend(["--lora",str(lora),"--scale",str(scale)])
    cmd.extend(["--scheduler",scheduler])
    return run_worker(cmd,task,report=print)
