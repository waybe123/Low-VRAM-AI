"""Opt-in per-user installers. Only verified archives are extracted."""
import hashlib, os, shutil, subprocess, tempfile, urllib.request, zipfile
from pathlib import Path

ROOT = Path(os.getenv("LOCALAPPDATA",Path.home()))/"LowVRAMAI"
CUDA = ROOT/"cuda-b13171"
MEDIA = ROOT/"media-2"
BASE = "https://github.com/ggml-org/llama.cpp/releases/download/b13171/"
PACKS = [
    (BASE+"llama-b13171-bin-win-cuda-12.4-x64.zip",
     "eeb76673d161f9711eccc069628d922ed2e21447f9204908a8b51c48bf07207b"),
    (BASE+"cudart-llama-bin-win-cuda-12.4-x64.zip",
     "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6")]
UV = ("https://github.com/astral-sh/uv/releases/download/0.13.16/uv-x86_64-pc-windows-msvc.zip",
      "340717c4fb84fe07e4ffe8fa44c2108626992f7a0c8607dfe780ff7cb915c351")

def fetch(spec,folder,report,local=None):
    url,digest=spec
    archive=local or folder/"package.zip"
    if not local:
        with urllib.request.urlopen(url,timeout=90) as source, archive.open("wb") as out:
            size=0
            while block:=source.read(1024*1024):
                out.write(block)
                size+=1
                if size%50==0: report(f"Downloaded {size} MiB of {url.split('/')[-1]}")
    with archive.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
            raise ValueError("Archive checksum mismatch")
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if Path(name).name!=name or ":" in name:
                raise ValueError("Unexpected archive layout")
        z.extractall(folder)
    if not local: archive.unlink()

def execute(*cmd,env=None):
    p=subprocess.run(cmd,env=env,capture_output=True,text=True,errors="replace",
                     creationflags=0x08000000,timeout=3600)
    if p.returncode: raise RuntimeError(p.stderr[-800:] or "Setup check failed")
    return p.stdout

def install(kind,report=print,archives=None):
    ROOT.mkdir(parents=True,exist_ok=True)
    if kind=="CUDA" and CUDA.exists():
        report("CUDA already installed")
        return
    if shutil.disk_usage(ROOT).free < (3 if kind=="CUDA" else 14)*2**30:
        raise OSError("Insufficient disk space for setup")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        stage=Path(tmp)
        if kind=="CUDA":
            target=stage/"runtime"
            target.mkdir()
            for i,pack in enumerate(PACKS):
                report("Checking CUDA package "+str(i+1))
                fetch(pack,target,report,archives[i] if archives else None)
            devices=execute(target/"llama-completion.exe","--list-devices")
            if "CUDA0" not in devices: raise RuntimeError("No supported CUDA device found")
            target.rename(CUDA)
        elif kind=="Media":
            report("Preparing isolated Python and CUDA media packages…")
            fetch(UV,stage,report)
            uv=stage/"uv.exe"
            env=dict(os.environ,UV_PYTHON_INSTALL_DIR=str(ROOT/"python"),
                     UV_NO_CONFIG="1",UV_NO_PROGRESS="1")
            py=MEDIA/"Scripts/python.exe"
            if not py.exists():
                execute(uv,"venv","--managed-python","--python","3.12",MEDIA,env=env)
            lock=Path(__file__).with_name("media-lock.txt")
            for gpu in (True,False):
                packages=[x for x in lock.read_text().splitlines() if x and ("+cu126" in x)==gpu]
                index="https://download.pytorch.org/whl/cu126" if gpu else "https://pypi.org/simple"
                report("Installing "+("PyTorch CUDA" if gpu else "media libraries"))
                execute(uv,"pip","install","--only-binary",":all:","--no-deps","--python",py,
                        "--index-url",index,*packages,env=env)
            execute(uv,"pip","check","--python",py,env=env)
            execute(py,"-I","-c","import torch, open_clip, diffusers; torch.zeros(1,device='cuda')")
            (MEDIA/"ready").touch()
        else: raise ValueError("Unknown setup option")
    report(kind+" ready")

STARTER="qwen2.5-0.5b-instruct-q4_k_m.gguf"
STARTER_SHA="74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"

def starter(directory,report=print):
    folder=Path(directory)
    target=folder/STARTER
    url=("https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/"
         "9217f5db79a29953eb74d5343926648285ec7e67/"+STARTER)
    def verify(path):
        with path.open("rb") as file:
            if hashlib.file_digest(file,"sha256").hexdigest()!=STARTER_SHA:
                raise ValueError("Unexpected model checksum. Choose another folder.")
    if target.exists():
        verify(target)
        return target
    if shutil.disk_usage(folder).free<600000000:
        raise OSError("Free at least 600 MB in the selected directory")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        part=Path(tmp)/"weights"
        with urllib.request.urlopen(url,timeout=90) as source,part.open("xb") as out:
            while block:=source.read(1024*1024):
                out.write(block)
                if out.tell()>491400032: raise ValueError("Unexpected model size")
                if out.tell()%(50*1024*1024)==0:
                    report(f"Qwen download {out.tell()*100//491400032}%")
        verify(part)
        part.rename(target)
    return target
