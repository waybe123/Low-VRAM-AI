"""Immutable model manifest and resumable, content-verified local installs."""
from pathlib import Path
import time, http.client, urllib.error
import hashlib,json,shutil,urllib.request,urllib.parse,os,stat

CATALOG=json.loads(Path(__file__).with_name("catalog.json").read_text())
NAMES={"lcm":"LCM LoRA + SD 1.5","motion4":"AnimateDiff Lightning 4-step + SD 1.5","wan":"Wan 2.1 1.3B • experimental","qwen":"Qwen2.5 0.5B Instruct","sd15":"Stable Diffusion 1.5",
       "motion":"AnimateDiff Lightning 2-step + SD 1.5","smol":"SmolVLM 256M","whisper":"Whisper Tiny English"}

ARCHITECTURES={"lcm":"Latent consistency LoRA","motion4":"SD 1.5 + temporal attention","qwen":"Qwen2 decoder","sd15":"Latent diffusion U-Net",
    "motion":"SD 1.5 + temporal attention","smol":"Idefics3","whisper":"Encoder-decoder",
    "wan":"Wan diffusion transformer"}

def components(key):
    return ["sd15",key] if key in ("motion","motion4","lcm") else [key]

def specs(key):
    entry=CATALOG[key]
    size=sum(file["size"] for k in components(key) for file in CATALOG[k]["files"])
    return dict(**entry,size=size,name=NAMES[key])

def verify(path,record):
    if path.stat().st_size!=record["size"]: return False
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()==record["sha"]

def safe(base,relative):
    path=Path(relative)
    if not path.parts or path.anchor or ".." in path.parts or ":" in relative: raise ValueError("Unsafe filename")
    target=base
    for name in ("",*path.parts):
        if name: target=target/name
        try: info=target.lstat()
        except FileNotFoundError: continue
        if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&1024:
            raise ValueError("Model folder contains a link")
    return target

def transfer(url,record,base,report=print,cancel=None):
    """Resume transient failures twice. Never retry integrity or user errors."""
    for attempt in range(3):
        try:
            return _transfer(url,record,base,report,cancel)
        except urllib.error.HTTPError as error:
            error.close()
            if error.code not in (408,500,502,503,504) or attempt==2:
                raise
        except (urllib.error.URLError,ConnectionError,TimeoutError,http.client.IncompleteRead):
            if attempt==2:
                raise
        delay=2**attempt
        report(f"Connection interrupted. Retrying in {delay}s")
        if cancel is None:
            time.sleep(delay)
        elif cancel.wait(delay):
            raise InterruptedError("Download paused")

def _transfer(url,record,base,report,cancel):
    dest=safe(base,record["file"])
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        if verify(dest,record): return dest
        raise ValueError(f"Existing file has a different checksum: {dest.name}. Choose another location.")
    if cancel and cancel.is_set(): raise InterruptedError("Download paused")
    part=safe(base,record["file"]+".partial")
    offset=part.stat().st_size if part.exists() else 0
    if part.exists() and part.stat().st_nlink>1: raise ValueError("Linked partial file")
    total=record["size"]
    if offset>total: raise ValueError("Oversized partial file")
    if offset<total:
        req=urllib.request.Request(url,headers={"Range":f"bytes={offset}-"} if offset else {})
        if __package__: from .installer import tls_context
        else: from installer import tls_context
        with urllib.request.urlopen(req,timeout=60,context=tls_context()) as response:
            if response.status==206:
                if not response.headers.get("Content-Range","").startswith(f"bytes {offset}-"):
                    raise ValueError("Invalid resume offset")
            elif response.status==200: offset=0
            else: raise ValueError("Download unavailable")
            with part.open("ab" if offset else "wb") as stream:
                last=-1
                while True:
                    if cancel and cancel.is_set(): raise InterruptedError("Download paused. Select the same model to resume.")
                    block=response.read(1024*1024)
                    if not block: break
                    if stream.tell()+len(block)>total: raise ValueError("Unexpected download size")
                    stream.write(block)
                    pct=stream.tell()*100//total
                    if pct//10!=last:
                        report(f"{dest.name} • {pct}%")
                        last=pct//10
    if part.stat().st_size<total: raise ConnectionError("Connection interrupted. Retry to resume.")
    if not verify(part,record):
        part.rename(part.with_suffix(".invalid-"+os.urandom(4).hex()))
        raise ValueError("Checksum mismatch. Retry to download a clean copy.")
    part.rename(dest)
    return dest

def starter_path(folder):
    """Reuse either layout without trusting a cached file before verification."""
    name=CATALOG["qwen"]["files"][0]["file"]
    folder=Path(folder)
    if safe(folder,name).exists() or safe(folder,name+".partial").exists():
        return folder
    nested=safe(folder,"weights/qwen")
    if safe(nested,name).exists() or safe(nested,name+".partial").exists():
        return nested
    return folder

def remaining_bytes(record,dest):
    if dest.exists(): return 0
    partial=safe(dest.parent,dest.name+".partial")
    offset=partial.stat().st_size if partial.exists() else 0
    return record["size"]-offset if offset<=record["size"] else record["size"]

def pending(key,folder):
    total=0
    for k in components(key):
        base=starter_path(folder) if k=="qwen" else safe(Path(folder),"weights/"+k)
        for record in CATALOG[k]["files"]:
            total+=remaining_bytes(record,safe(base,record["file"]))
    return total

def acquire(key,folder,report=print,cancel=None):
    root=safe(Path(folder),"weights")
    root.mkdir(parents=True,exist_ok=True)
    targets={}
    files=[]
    for k in components(key):
        item=CATALOG[k]
        base=starter_path(folder) if k=="qwen" else safe(root,k)
        for record in item["files"]:
            dest=safe(base,record["file"])
            url="https://huggingface.co/"+record.get("repo",item["repo"])+"/resolve/"+record.get("rev",item["rev"])+"/"+urllib.parse.quote(record.get("remote",record["file"]))
            files.append((url,record,base,dest))
        targets[k]=str(dest if len(item["files"])==1 else base)
    need=sum(remaining_bytes(f,p) for _,f,_,p in files)
    if need and shutil.disk_usage(root).free<need+128*1024**2: raise OSError("Insufficient disk space")
    for url,record,base,_ in files:
        if cancel and cancel.is_set(): raise InterruptedError("Download paused")
        transfer(url,record,base,report,cancel)
    if key=="lcm": return {"Image":targets["sd15"],"lora":targets[key]}
    if key in ("motion","motion4"):
        return {"Video":targets["sd15"],"Animate":targets["sd15"],"adapter":targets[key]}
    return {task:targets[key] for task in CATALOG[key]["tasks"]}
