"""Synchronous SDK. Memory units are MiB."""
import os, time, json, subprocess, threading, shutil
from pathlib import Path
import psutil

M = 2**20
def hardware():
    ram = psutil.virtual_memory()
    data = dict(available=ram.available//M,total=ram.total//M,gpu="CPU",free=0,vram=0)
    exe = Path(os.environ.get("SystemRoot","C:/Windows"))/"System32/nvidia-smi.exe"
    if exe.exists():
        try:
            name,total,free = subprocess.check_output([str(exe),"-i","0",
                "--query-gpu=name,memory.total,memory.free","--format=csv,noheader,nounits"],
                creationflags=0x08000000,timeout=3,text=True).strip().split(", ")
            data.update(gpu=name,free=int(free),vram=int(total))
        except (ValueError,OSError,subprocess.SubprocessError): pass
    return data

def budget(weights,layers,heads,dim,limit,available):
    # FP16 K and V. Reserve 2 GiB for OS and 768 MiB for compute buffers.
    per_token = 4*layers*heads*dim
    if min(layers,heads,dim,limit)<=0: raise ValueError("Invalid GGUF metadata")
    for ctx in (8192,4096,2048,1024,512):
        kv = (ctx*per_token+M-1)//M
        if ctx<=limit and weights+kv+2816<=available:
            return dict(context=ctx,kv=kv,weights=weights,estimated=weights+kv+768)
    raise MemoryError("Insufficient available RAM or context below 512")

def plan(path):
    from gguf import GGUFReader
    fields = GGUFReader(path).fields
    arch = fields["general.architecture"].contents()
    if arch not in ("qwen2","llama","mistral"): raise ValueError("Unsupported GGUF architecture")
    def get(key): return int(fields[arch+"."+key].contents())
    heads = get("attention.head_count")
    return dict(architecture=arch,**budget((Path(path).stat().st_size+M-1)//M,
        get("block_count"),get("attention.head_count_kv") if arch+".attention.head_count_kv" in fields else heads,
        get("embedding_length")//heads,get("context_length"),hardware()["available"]))

def chat(path,prompt,batch=128):
    import re, sys
    config = plan(path)
    exe = Path(sys.executable if getattr(sys,"frozen",False) else __file__).parent/"llama"/"llama-completion.exe"
    start = time.perf_counter()
    proc = subprocess.run([str(exe),"-m",str(Path(path).resolve()),"-c",str(config["context"]),
        "-b",str(batch),"-t","6","-ngl","0","-n","128","--temp","0","-s","42",
        "-cnv","-st","--no-display-prompt","-p",prompt],stdin=subprocess.DEVNULL,
        capture_output=True,encoding="utf8",errors="replace",timeout=300,creationflags=0x08000000)
    if proc.returncode: raise RuntimeError(proc.stderr[-600:])
    rates=re.findall(r"eval time.*?([0-9.]+) tokens per second",proc.stderr)
    return dict(text=proc.stdout.strip(),plan=config,batch=batch,
        wall_s=round(time.perf_counter()-start,3),tokens_per_s=float(rates[-1]) if rates else None)

def speak(prompt,output):
    ps = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",
        "Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$s.SetOutputToWaveFile($env:LVA_PATH); $s.Speak($env:LVA_TEXT); $s.Dispose()"],
        env=dict(os.environ,LVA_TEXT=prompt,LVA_PATH=str(Path(output).resolve())),
        check=True,creationflags=0x08000000,timeout=120)
    if Path(output).stat().st_size<45: raise RuntimeError("No speech generated")
    return str(output)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("prompt")
    args=p.parse_args()
    print(json.dumps(dict(host=hardware(),runs=[chat(args.model,args.prompt,b) for b in (512,128)]),indent=2))

