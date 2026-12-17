"""Opt-in per-user installers. Only verified archives are extracted."""
import hashlib, os, re, stat, shutil, subprocess, tempfile, urllib.request, zipfile
from pathlib import Path

ROOT = Path(os.getenv("LOCALAPPDATA",Path.home()))/"LowVRAMAI"
CUDA = ROOT/"cuda-b13171"
MEDIA = ROOT/"media-3"
BASE = "https://github.com/ggml-org/llama.cpp/releases/download/b13171/"
PACKS = [
    (BASE+"llama-b13171-bin-win-cuda-12.4-x64.zip",
     "eeb76673d161f9711eccc069628d922ed2e21447f9204908a8b51c48bf07207b"),
    (BASE+"cudart-llama-bin-win-cuda-12.4-x64.zip",
     "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6")]
UV = ("https://github.com/astral-sh/uv/releases/download/0.13.16/uv-x86_64-pc-windows-msvc.zip",
      "340717c4fb84fe07e4ffe8fa44c2108626992f7a0c8607dfe780ff7cb915c351")

def tls_context():
    # A fresh Windows installation can have an incomplete root store.
    import ssl,certifi
    context=ssl.create_default_context()
    context.load_verify_locations(cafile=certifi.where())
    return context

def archive_limit(spec):
    if spec==PACKS[0]: return 377856069
    if spec==PACKS[1]: return 391443627
    if spec==VULKAN: return 32695812
    return 64*2**20

def fetch(spec,folder,report,local=None,cancel=None):
    url,digest=spec
    archive=local or folder/"package.zip"
    if not local:
        # Stop even a chunked response before it can exhaust the setup drive.
        limit=archive_limit(spec)
        with urllib.request.urlopen(url,timeout=90,context=tls_context()) as source, archive.open("wb") as out:
            if int(source.headers.get("Content-Length","0"))>limit:
                raise ValueError("Dependency download exceeds budget")
            size=0
            received=0
            while block:=source.read(1024*1024):
                if cancel and cancel.is_set(): raise InterruptedError("Setup cancelled")
                received+=len(block)
                if received>limit: raise ValueError("Dependency download exceeds budget")
                out.write(block)
                size+=1
                if size%50==0: report(f"Downloaded {size} MiB of {url.split('/')[-1]}")
    with archive.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
            raise ValueError("Archive checksum mismatch")
    with zipfile.ZipFile(archive) as z:
        seen=set()
        for item in z.infolist():
            name=item.filename
            if (not name or Path(name).name!=name or any(x in name for x in (":","/","\\"))
                    or name in (".","..") or name.endswith((".", " ")) or name.casefold() in seen
                    or stat.S_ISLNK(item.external_attr>>16) or name.lower()=="package.zip"
                    or re.match(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)",name,re.I)):
                raise ValueError("Unexpected archive layout")
            seen.add(name.casefold())
        if sum(x.file_size for x in z.infolist())>3*2**30:
            raise ValueError("Unpacked dependency exceeds the installation budget")
        z.extractall(folder)
    if not local: archive.unlink()

def execute(*cmd,env=None,cancel=None):
    if __package__: from .runtime import launch
    else: from runtime import launch
    p=launch(cmd,env=env,capture_output=True,text=True,errors="replace",
             creationflags=0x08000000,timeout=3600,cancel=cancel)
    if p.returncode: raise RuntimeError(p.stderr[-800:] or "Setup check failed")
    return p.stdout

def install(kind,report=print,archives=None,cancel=None):
    ROOT.mkdir(parents=True,exist_ok=True)
    if kind=="CUDA" and (CUDA/"llama-completion.exe").is_file():
        verify_native(CUDA,"cuda")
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
                fetch(pack,target,report,archives[i] if archives else None,cancel)
            verify_native(target,"cuda")
            devices=execute(target/"llama-completion.exe","--list-devices",env=native_env())
            if "CUDA0" not in devices: raise RuntimeError("No supported CUDA device found")
            target.rename(CUDA)
        elif kind=="Media":
            report("Preparing isolated Python and CUDA media packages…")
            fetch(UV,stage,report,cancel=cancel)
            uv=stage/"uv.exe"
            env=dict(native_env(),UV_PYTHON_INSTALL_DIR=str(ROOT/"python"),
                     UV_NO_CONFIG="1",UV_NO_PROGRESS="1")
            py=MEDIA/"Scripts/python.exe"
            if not py.exists():
                execute(uv,"venv","--managed-python","--python","3.12",MEDIA,env=env,cancel=cancel)
            lock=Path(__file__).with_name("media-lock.txt")
            for gpu in (True,False):
                if cancel and cancel.is_set(): raise InterruptedError("Setup cancelled")
                packages=[x for x in lock.read_text().splitlines() if x and ("+cu126" in x)==gpu]
                index="https://download.pytorch.org/whl/cu126" if gpu else "https://pypi.org/simple"
                report("Installing "+("PyTorch CUDA" if gpu else "media libraries"))
                manifest=stage/"requirements.txt"
                manifest.write_text("\n".join(packages)+"\n",encoding="ascii")
                execute(uv,"pip","install","--require-hashes","--only-binary",":all:","--no-deps",
                        "--python",py,"--index-url",index,"-r",manifest,env=env,cancel=cancel)
            report("Checking dependencies and initializing CUDA. First launch can take several minutes.")
            execute(uv,"pip","check","--python",py,env=env)
            execute(py,"-I","-c","import torch, open_clip, diffusers, peft, cv2; torch.zeros(1,device='cuda')",env=env)
            (MEDIA/"ready").touch()
        else: raise ValueError("Unknown setup option")
    report(kind+" ready")

STARTER="qwen2.5-0.5b-instruct-q4_k_m.gguf"
STARTER_SHA="74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"

def starter(directory,report=print,cancel=None):
    if __package__: from .library import transfer,CATALOG,starter_path
    else: from library import transfer,CATALOG,starter_path
    rec=CATALOG["qwen"]
    file=rec["files"][0]
    folder=starter_path(directory)
    url="https://huggingface.co/"+rec["repo"]+"/resolve/"+rec["rev"]+"/"+file["file"]
    if not (folder/STARTER).exists() and shutil.disk_usage(folder).free<600000000:
        raise OSError("Free at least 600 MB in the selected directory")
    return transfer(url,file,folder,report,cancel)

CRT=ROOT/"vc-14.51"
CRT_URL="https://files.pythonhosted.org/packages/98/33/be9ef68901200813fc174a06758b4ae48ca4eb58fa783280dd879d5fd048/msvc_runtime-14.51.36231-cp312-cp312-win_amd64.whl"
CRT_SHA="89f70d1a37bb64164cdb09d02dd82d6b1400e1310be2995b4ed5a9f23efe2222"
DLLS=("msvcp140.dll","vcruntime140.dll","vcruntime140_1.dll")

def verify_native(folder,kind):
    """Check the selected entry point and the full DLL set before loading."""
    if __package__: from .native_pins import PINS
    else: from native_pins import PINS
    expected=PINS[kind]
    folder=Path(folder)
    def regular(path):
        return not (getattr(path.lstat(),"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT
                    or path.is_symlink())
    if not regular(folder): raise ValueError("Unexpected native directory link")
    actual={p.name.lower() for p in folder.iterdir() if p.suffix.lower()==".dll"}
    if kind=="cpu":
        # Portable builds omit implementation DLLs for unused upstream tools.
        expected={n:h for n,h in expected.items() if not n.endswith("-impl.dll")
                  or n=="llama-completion-impl.dll" or n in actual}
    if actual!={name for name in expected if name.endswith(".dll")}:
        raise ValueError(f"Unexpected {kind} DLL set. Restore the verified package.")
    for name,digest in expected.items():
        path=folder/name
        if not regular(path) or not path.is_file(): raise ValueError("Invalid native file")
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
                raise ValueError(f"Integrity check failed for {name}. Restore the verified package.")

def native_env():
    env=os.environ.copy()
    env.pop("GGML_BACKEND_PATH",None)
    if CRT.is_dir():
        verify_native(CRT,"crt")
        env["PATH"]=str(CRT)+os.pathsep+env.get("PATH","")
    return env

def needs_runtime():
    system=Path(os.environ["SystemRoot"])/"System32"
    return not any(all((d/name).is_file() for name in DLLS) for d in (system,CRT))

def install_runtime(archive=None):
    """Install only the three runtime libraries, never execute wheel code."""
    import io
    if archive:
        payload=Path(archive).read_bytes()
    else:
        with urllib.request.urlopen(CRT_URL,timeout=60,context=tls_context()) as source:
            payload=source.read(2052034)
    if hashlib.sha256(payload).hexdigest()!=CRT_SHA:
        raise ValueError("Unexpected Visual C++ support package checksum")
    CRT.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(payload)) as package,tempfile.TemporaryDirectory(dir=CRT) as tmp:
        for dll in DLLS:
            file=Path(tmp)/dll
            file.write_bytes(package.read("msvc_runtime-14.51.36231.data/data/Scripts/"+dll))
            file.replace(CRT/dll)

WAN=ROOT/"sd-vulkan-25168e5"
VULKAN=("https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1254-25168e5/sd-master-25168e5-bin-win-vulkan-x64.zip",
        "e0f46b175265d4bff5ae3696c7d333db9b9d438ef7ae50f41f0e3b3f65393e0f")

def install_wan(report=print,cancel=None,archive=None):
    if (WAN/"sd-cli.exe").exists():
        verify_native(WAN,"wan")
        return
    ROOT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        dest=Path(folder)/"engine"
        dest.mkdir()
        fetch(VULKAN,dest,report,archive,cancel)
        verify_native(dest,"wan")
        execute(dest/"sd-cli.exe","--list-devices",env=native_env())
        dest.rename(WAN)
