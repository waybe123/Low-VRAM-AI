"""Synchronous SDK. Memory units are MiB."""
import os, time, json, subprocess
from contextlib import contextmanager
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

def metadata(path):
    """Read GGUF scalar metadata without materializing vocabulary or tensors."""
    import struct
    with Path(path).open("rb") as stream:
        size=os.fstat(stream.fileno()).st_size
        def unpack(fmt):
            n=struct.calcsize("<"+fmt)
            raw=stream.read(n)
            if len(raw)!=n: raise ValueError("Truncated GGUF header")
            return struct.unpack("<"+fmt,raw)[0]
        def string():
            n=unpack("Q")
            if n>1048576: raise ValueError("Oversized GGUF string")
            data=stream.read(n)
            if len(data)!=n: raise ValueError("Truncated GGUF string")
            return data.decode("utf8")
        if stream.read(4)!=b"GGUF" or unpack("I") not in (2,3):
            raise ValueError("Expected little-endian GGUF v2 or v3")
        unpack("Q")
        count=unpack("Q")
        if count>65536: raise ValueError("Too many metadata entries")
        formats={0:"B",1:"b",2:"H",3:"h",4:"I",5:"i",6:"f",7:"?",10:"Q",11:"q",12:"d"}
        fields={}
        for _ in range(count):
            key=string()
            kind=unpack("I")
            if kind==9:
                item,n=unpack("I"),unpack("Q")
                if n>16000000: raise ValueError("Oversized metadata array")
                if item==8:
                    for _ in range(n):
                        length=unpack("Q")
                        if length>size-stream.tell(): raise ValueError("Truncated array")
                        stream.seek(length,1)
                elif item in formats:
                    stream.seek(n*struct.calcsize("<"+formats[item]),1)
                else: raise ValueError("Unsupported array type")
                if stream.tell()>size: raise ValueError("Truncated array")
            elif kind==8: fields[key]=string()
            elif kind in formats: fields[key]=unpack(formats[kind])
            else: raise ValueError("Unknown GGUF field type")
        return fields

def plan(path):
    fields=metadata(path)
    arch=fields["general.architecture"]
    if arch not in ("qwen2","llama","mistral"): raise ValueError("Unsupported GGUF architecture")
    def get(key): return int(fields[arch+"."+key])
    heads=get("attention.head_count")
    if heads<=0: raise ValueError("Invalid head count")
    return dict(architecture=arch,layers=get("block_count"),**budget((Path(path).stat().st_size+M-1)//M,
        get("block_count"),get("attention.head_count_kv") if arch+".attention.head_count_kv" in fields else heads,
        get("embedding_length")//heads,get("context_length"),hardware()["available"]))

def layers_for(config,free):
    usable=free-config["kv"]-1152
    return max(0,min(config["layers"]+1,usable*(config["layers"]+1)//config["weights"]))

@contextmanager
def reservation(timeout=300):
    """OS releases the byte lock even if a client dies."""
    import msvcrt
    if __package__: from .installer import ROOT
    else: from installer import ROOT
    ROOT.mkdir(parents=True,exist_ok=True)
    with (ROOT/"inference.lock").open("a+b") as handle:
        end=time.monotonic()+timeout
        while True:
            try:
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError:
                if time.monotonic()>=end: raise TimeoutError("Another workload is still running")
                time.sleep(.25)
        try: yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)

def chat(path,prompt,batch=None,backend="auto"):
    with reservation():
        return _generate(path,prompt,batch,backend)

def _generate(path,prompt,batch,backend):
    import re,sys
    if __package__: from .installer import CUDA
    else: from installer import CUDA
    if backend not in ("auto","cpu","cuda"): raise ValueError("Invalid backend")
    config=plan(path)
    exe=Path(sys.executable if getattr(sys,"frozen",False) else __file__).parent/"llama"/"llama-completion.exe"
    if not getattr(sys,"frozen",False) and os.getenv("LVA_LLAMA_DIR"):
        exe=Path(os.environ["LVA_LLAMA_DIR"])/exe.name
    gpu=CUDA/exe.name
    layers=layers_for(config,hardware()["free"]) if gpu.exists() and backend!="cpu" else 0
    if backend=="cuda" and not layers: raise MemoryError("CUDA unavailable or insufficient free VRAM")
    start=time.perf_counter()
    retries=[]
    for count in ([layers,0] if layers and backend=="auto" else [layers]):
        device="cuda" if count else "cpu"
        profile=profile_path(path,device)
        selected=batch or 128
        if batch is None and profile.exists():
            try:
                saved=json.loads(profile.read_text())["batch"]
                if saved in (128,512): selected=saved
            except (ValueError,KeyError,TypeError,OSError): pass
        proc=subprocess.run([str(gpu if count else exe),"-m",str(Path(path).resolve()),
            "-c",str(config["context"]),"-b",str(selected),"-t","6","-ngl",str(count),
            "-n","128","--temp","0","-s","42","--verbosity","4","-cnv","-st",
            "--no-display-prompt","-p",prompt],stdin=subprocess.DEVNULL,
            capture_output=True,encoding="utf8",errors="replace",timeout=300,creationflags=0x08000000)
        actual=re.search(r"offloaded (\d+)/\d+ layers to GPU",proc.stderr)
        used=int(actual.group(1)) if actual else 0
        if proc.returncode or (count and not used):
            if count and backend=="auto":
                retries.append("CUDA failed or offloaded no layers. Retried on CPU.")
                continue
            raise RuntimeError(proc.stderr[-600:])
        rate=re.search(r"common_perf_print:\s+eval time.*?([0-9.]+) tokens per second",proc.stderr)
        buffers=re.findall(r"CUDA0\s+(\w+) buffer size =\s*([0-9.]+) MiB",proc.stderr)
        return dict(text=proc.stdout.strip(),plan=config,batch=selected,backend=device,
            gpu_layers=used,cuda_buffers_MiB=dict(buffers),recovery=retries,
            wall_s=round(time.perf_counter()-start,3),tokens_per_s=float(rate[1]) if rate else None)

def profile_path(path,device):
    import hashlib
    if __package__: from .installer import ROOT
    else: from installer import ROOT
    stat=Path(path).stat()
    key=f"{Path(path).resolve()}-{stat.st_size}-{stat.st_mtime_ns}-{device}"
    return ROOT/"profiles"/(hashlib.sha256(key.encode()).hexdigest()+".json")

def tune(path,backend="auto"):
    prompt="Describe the water cycle in three short sentences."
    trials=[chat(path,prompt,b,backend) for b in (128,512)]
    best=min(trials,key=lambda x:x["wall_s"])
    if trials[0]["text"]!=trials[1]["text"] or not best["text"]:
        raise ValueError("Outputs differ or empty. Profile not saved.")
    profile=profile_path(path,best["backend"])
    profile.parent.mkdir(parents=True,exist_ok=True)
    profile.write_text(json.dumps(dict(batch=best["batch"],wall_s=best["wall_s"])))
    return trials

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
