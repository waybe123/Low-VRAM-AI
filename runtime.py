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

from functools import lru_cache

@lru_cache(maxsize=16)
def _cached_metadata(path,size,modified):
    return metadata(path)

def plan(path,backend="auto",layer_limit=None):
    path=Path(path).resolve()
    info=path.stat()
    fields=_cached_metadata(path,info.st_size,info.st_mtime_ns)
    arch=fields["general.architecture"]
    if arch not in ("qwen2","llama","mistral"): raise ValueError("Unsupported GGUF architecture")
    def get(key): return int(fields[arch+"."+key])
    heads=get("attention.head_count")
    if heads<=0: raise ValueError("Invalid head count")
    weights=(info.st_size+M-1)//M
    available=psutil.virtual_memory().available//M
    blocks=get("block_count")
    def fit(room):
        return dict(architecture=arch,layers=blocks,**budget(weights,blocks,
            get("attention.head_count_kv") if arch+".attention.head_count_kv" in fields else heads,
            get("embedding_length")//heads,get("context_length"),room))
    try:
        return fit(available)
    except MemoryError:
        if __package__: from .installer import CUDA
        else: from installer import CUDA
        if backend=="cpu" or not (CUDA/"llama-completion.exe").is_file(): raise
        # Only count 70% of estimated offloaded weight savings. Retain headroom for mapping and staging.
        free=hardware()["free"]
        candidate=fit(available+weights)
        layers=min(layers_for(candidate,free),layer_limit if layer_limit is not None else blocks+1)
        credit=int(.70*weights*layers/(blocks+1))
        config=fit(available+credit)
        config.update(required_layers=layers,host_credit=credit)
        return config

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

def launch(cmd,*,cancel=None,progress=None,stream_text=None,**kwargs):
    """Drain both pipes while waiting. Always reap the owned process on exceptions."""
    if cancel is None and progress is None and stream_text is None:
        return subprocess.run(cmd,**kwargs)
    import threading
    timeout=kwargs.pop("timeout",1800)
    kwargs.pop("capture_output",None)
    if cancel and cancel.is_set(): raise InterruptedError("Cancelled")
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kwargs) as proc:
        out,err=[],[]
        def read(stream,buffer):
            if stream is proc.stdout and stream_text:
                while token:=stream.read(1):
                    buffer.append(token)
                    stream_text(token)
                return
            for line in stream:
                buffer.append(line)
                if progress and line.startswith("STAGE "): progress(line.strip())
        readers=[threading.Thread(target=read,args=(pipe,buffer)) for pipe,buffer in
                 ((proc.stdout,out),(proc.stderr,err))]
        for t in readers: t.start()
        end=time.monotonic()+timeout
        try:
            while proc.poll() is None:
                if cancel and cancel.is_set(): raise InterruptedError("Cancelled")
                if time.monotonic()>end: raise TimeoutError("Job timed out")
                time.sleep(.1)
        finally:
            if proc.poll() is None: proc.kill()
            proc.wait()
            for t in readers: t.join()
        return subprocess.CompletedProcess(cmd,proc.returncode,"".join(out),"".join(err))

def chat(path,prompt,batch=None,backend="auto",**options):
    with reservation():
        return _generate(path,prompt,batch,backend,**options)

def qwen_dialogue(history,prompt,context):
    """Format complete turns only, conservatively budgeting one token per UTF-8 byte."""
    def turn(role,text):
        clean=text.replace("<|","< |")
        return f"<|im_start|>{role}\n{clean}<|im_end|>\n"
    body=turn("user",prompt)+"<|im_start|>assistant\n"
    limit=context-132
    if len(body.encode())>limit:
        raise ValueError("Shorten this message or start a new conversation")
    for user,answer in reversed(history):
        pair=turn("user",user)+turn("assistant",answer.removesuffix("[end of text]").strip())
        if len((pair+body).encode())>limit: break
        body=pair+body
    return body

def _generate(path,prompt,batch,backend,cancel=None,layer_limit=None,kv="f16",context=None,stream_text=None,history=()):
    import re,sys
    if __package__: from .installer import CUDA,native_env,verify_native
    else: from installer import CUDA,native_env,verify_native
    if backend not in ("auto","cpu","cuda"): raise ValueError("Invalid backend")
    config=plan(path,backend,layer_limit)
    exe=Path(sys.executable if getattr(sys,"frozen",False) else __file__).parent/"llama"/"llama-completion.exe"
    if not getattr(sys,"frozen",False) and os.getenv("LVA_LLAMA_DIR"):
        exe=Path(os.environ["LVA_LLAMA_DIR"])/exe.name
    gpu=CUDA/exe.name
    layers=layers_for(config,hardware()["free"]) if gpu.exists() and backend!="cpu" else 0
    if layer_limit is not None: layers=min(layers,max(0,int(layer_limit)))
    if kv not in ("f16","q8_0"): raise ValueError("Unsupported cache type")
    if context is not None:
        if not 512<=context<=config["context"]: raise ValueError("Context exceeds safe plan")
        config["kv"]=(config["kv"]*context+config["context"]-1)//config["context"]
        config["context"]=context
    mode=["-cnv","-st"]
    if history:
        if config["architecture"]!="qwen2":
            raise ValueError("Conversation history requires Qwen2 chat")
        prompt=qwen_dialogue(history,prompt,config["context"])
        mode=["-no-cnv"]
    if kv=="q8_0": config["kv"]=(config["kv"]*17+31)//32
    config["estimated"]=config["weights"]+config["kv"]+768
    if layers<config.get("required_layers",0): raise MemoryError("GPU budget changed. Recheck free memory.")
    if backend=="cuda" and not layers: raise MemoryError("CUDA unavailable or insufficient free VRAM")
    start=time.perf_counter()
    retries=[]
    for count in ([layers,0] if layers and backend=="auto" and not config.get("required_layers") else [layers]):
        device="cuda" if count else "cpu"
        profile=profile_path(path,device)
        selected=batch or 128
        if batch is None and profile.exists():
            try:
                saved=json.loads(profile.read_text())["batch"]
                if saved in (128,512): selected=saved
            except (ValueError,KeyError,TypeError,OSError): pass
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            prompt_file=Path(tmp)/"prompt.txt"
            prompt_file.write_text(prompt,encoding="utf8")
            binary=(gpu if count else exe).absolute()
            verify_native(binary.parent,device)
            proc=launch([str(binary),"-m",str(Path(path).resolve()),
                *([] if count else ["--no-repack"]),
                "-c",str(config["context"]),"-b",str(selected),"-ub",str(min(selected,256)),
                "-ctk",kv,"-ctv",kv,"-t","6","-ngl",str(count),
                "-n","128","--temp","0","-s","42","--verbosity","4",*mode,
                "--no-display-prompt","-f",str(prompt_file)],stdin=subprocess.DEVNULL,env=native_env(),cwd=tmp,
                capture_output=True,encoding="utf8",errors="replace",timeout=300,
                creationflags=0x08000000,cancel=cancel,stream_text=stream_text)
        actual=re.search(r"offloaded (\d+)/\d+ layers to GPU",proc.stderr)
        used=int(actual.group(1)) if actual else 0
        if proc.returncode or (count and not used):
            if count and backend=="auto" and not config.get("required_layers"):
                retries.append("CUDA failed or offloaded no layers. Retried on CPU.")
                continue
            detail=proc.stderr[-600:] or "Check Visual C++ in Setup."
            raise RuntimeError(f"{device} engine exit {proc.returncode} (0x{proc.returncode & 0xffffffff:08X})\n{detail}")
        rate=re.search(r"common_perf_print:\s+eval time.*?([0-9.]+) tokens per second",proc.stderr)
        buffers=re.findall(r"CUDA0\s+(\w+) buffer size =\s*([0-9.]+) MiB",proc.stderr)
        return dict(text=proc.stdout.strip(),plan=config,batch=selected,backend=device,
            gpu_layers=used,cache=kv,cuda_buffers_MiB=dict(buffers),recovery=retries,
            wall_s=round(time.perf_counter()-start,3),tokens_per_s=float(rate[1]) if rate else None)

def profile_path(path,device):
    import hashlib
    if __package__: from .installer import ROOT
    else: from installer import ROOT
    stat=Path(path).stat()
    key=f"{Path(path).resolve()}-{stat.st_size}-{stat.st_mtime_ns}-{device}"
    return ROOT/"profiles"/(hashlib.sha256(key.encode()).hexdigest()+".json")

def tune(path,backend="auto",cancel=None,objective="speed"):
    prompt="Describe the water cycle in three short sentences."
    if objective not in ("speed","memory","balanced"): raise ValueError("Unsupported objective")
    trials=[chat(path,prompt,b,backend,cancel=cancel) for b in (128,512)]
    def cost(row):
        buffers=sum(float(v) for v in row["cuda_buffers_MiB"].values())
        return (row["wall_s"],buffers)
    fastest,least=[min(cost(t)[i] for t in trials) for i in (0,1)]
    def score(t):
        delay,memory=cost(t)
        if objective=="memory": return memory,delay
        if objective=="balanced": return delay/fastest+memory/max(1,least),delay
        return delay,memory
    if trials[0]["backend"]!=trials[1]["backend"]: raise ValueError("Different devices. No profile saved.")
    best=min(trials,key=score)
    if trials[0]["text"]!=trials[1]["text"] or not best["text"]:
        raise ValueError("Outputs differ or empty. Profile not saved.")
    profile=profile_path(path,best["backend"])
    profile.parent.mkdir(parents=True,exist_ok=True)
    profile.write_text(json.dumps(dict(batch=best["batch"],wall_s=best["wall_s"],objective=objective)))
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

def video_policy(info,width,height,frames):
    """Conservative range of the resident 512 by 320 laptop trial."""
    if (3600<=info["available"]<6000 and info["free"]>=5000
            and width*height<=512*320 and max(width,height)<=512 and frames<=16):
        return "resident"
    return "offload"

def run_worker(cmd,task,report=lambda message: None,cancel=None,progress=None,first_policy="offload"):
    """Only retry a typed CUDA allocation failure. Preserve inputs and allocator limit."""
    if __package__: from .installer import native_env
    else: from installer import native_env
    cmd=list(cmd)
    env=native_env()
    if len(cmd)>5 and str(cmd[2]).endswith("media.py"):
        env["LVA_MEDIA_PROMPT"]=cmd[5]
        cmd[5]="@local-prompt"
    with reservation():
        if first_policy not in ("offload","resident"):
            raise ValueError("Unknown initial memory policy")
        if first_policy=="resident" and hardware()["free"]<5000:
            first_policy="offload"
            if progress: progress("VRAM changed • using component offload")
        for policy in (first_policy,"sequential"):
            result=launch([*cmd,"--policy",policy],capture_output=True,cancel=cancel,progress=progress,timeout=1800,env=env,
                                  encoding="utf8",errors="replace",creationflags=0x08000000)
            if not result.returncode: return result.stdout
            detail=result.stderr.strip().splitlines()
            try: failure=json.loads(detail[-1])
            except (ValueError,IndexError): failure={}
            if (result.returncode!=42 or not isinstance(failure,dict)
                or failure.get("error")!="cuda_oom" or policy=="sequential"
                or task not in ("Image","Inpaint","Remix","Video","Animate")):
                raise RuntimeError(result.stderr[-1000:] or f"Worker exited {result.returncode}")
            report(failure)
