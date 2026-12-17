"""Refresh reviewed Windows wheel pins with CPython 3.12 x64 and packaging installed."""
import json,re,sys,time,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename

tags=set(sys_tags())

def read(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(url,timeout=20) as response:
                return response.read().decode()
        except OSError:
            if i==2: raise
            time.sleep(2**i)

def pin(spec):
    name,version=spec.split("==")
    if version.endswith("+cu126"):
        page=urllib.parse.unquote(read(f"https://download.pytorch.org/whl/cu126/{name}/"))
        file=f"{name}-{version}-cp312-cp312-win_amd64.whl"
        hashes=re.findall("/"+re.escape(file)+r"#sha256=([0-9a-f]{64})",page)
    else:
        files=json.loads(read(f"https://pypi.org/pypi/{name}/{version}/json"))["urls"]
        hashes=[item["digests"]["sha256"] for item in files if not item["yanked"]
                and item["filename"].endswith(".whl") and parse_wheel_filename(item["filename"])[3]&tags]
    if not hashes: raise ValueError("No compatible wheel for "+spec)
    return spec+"".join(" --hash=sha256:"+h for h in sorted(set(hashes)))

if __name__=="__main__":
    if sys.version_info[:2]!=(3,12) or "win_amd64" not in {tag.platform for tag in tags}:
        raise SystemExit("Run on Windows x64 with Python 3.12")
    path=Path(__file__).with_name("media-lock.txt")
    with ThreadPoolExecutor(4) as pool:
        lines=list(pool.map(pin,[line.split()[0] for line in path.read_text().splitlines() if line.strip()]))
    path.write_text("\n".join(lines)+"\n",encoding="ascii")
