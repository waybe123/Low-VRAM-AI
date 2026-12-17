"""Immutable model manifest and resumable, content-verified local installs."""
from pathlib import Path
import hashlib,json,shutil,urllib.request,urllib.parse,os,stat

CATALOG=json.loads(Path(__file__).with_name("catalog.json").read_text())
NAMES={"wan":"Wan 2.1 1.3B • experimental","qwen":"Qwen2.5 0.5B Instruct","sd15":"Stable Diffusion 1.5",
       "motion":"AnimateDiff Lightning + SD 1.5","smol":"SmolVLM 256M","whisper":"Whisper Tiny English"}

def components(key):
    return ["sd15","motion"] if key=="motion" else [key]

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
    for name in path.parts:
        target=target/name
        try: info=target.lstat()
        except FileNotFoundError: continue
        if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&1024:
            raise ValueError("Model folder contains a link")
    return target

def transfer(url,record,base,report=print,cancel=None):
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
        with urllib.request.urlopen(req,timeout=60) as response:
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
    if part.stat().st_size<total: raise IOError("Connection interrupted. Retry to resume.")
    if not verify(part,record):
        part.rename(part.with_suffix(".invalid-"+os.urandom(4).hex()))
        raise ValueError("Checksum mismatch. Retry to download a clean copy.")
    part.rename(dest)
    return dest

def acquire(key,folder,report=print,cancel=None):
    root=safe(Path(folder),"weights")
    root.mkdir(parents=True,exist_ok=True)
    targets={}
    files=[]
    for k in components(key):
        item=CATALOG[k]
        base=safe(root,k)
        for record in item["files"]:
            dest=safe(base,record["file"])
            url="https://huggingface.co/"+record.get("repo",item["repo"])+"/resolve/"+record.get("rev",item["rev"])+"/"+urllib.parse.quote(record.get("remote",record["file"]))
            files.append((url,record,base,dest))
        targets[k]=str(dest if len(item["files"])==1 else base)
    need=sum(f["size"] for _,f,_,p in files if not p.exists())
    if shutil.disk_usage(root).free<need+128*1024**2: raise OSError("Insufficient disk space")
    for url,record,base,_ in files:
        if cancel and cancel.is_set(): raise InterruptedError("Download paused")
        transfer(url,record,base,report,cancel)
    if key=="motion":
        return {"Video":targets["sd15"],"Animate":targets["sd15"],"adapter":targets["motion"]}
    return {task:targets[key] for task in CATALOG[key]["tasks"]}
