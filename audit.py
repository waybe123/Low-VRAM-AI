"""Read public PyPI advisory metadata for pinned distributions only."""
import json,urllib.request,concurrent.futures,time
from pathlib import Path
def query(spec):
    name,version=spec.split("==")
    version=version.split("+")[0]
    for delay in (1,2,4):
        try:
            with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json",timeout=20) as f:
                data=json.load(f)
            return spec,[{"id":v["id"],"fix":v.get("fixed_in",[]),"url":v.get("link")} for v in data["vulnerabilities"] if not v.get("withdrawn")]
        except (OSError,ValueError,KeyError): time.sleep(delay)
    return spec,None
if __name__=="__main__":
    specs=set()
    for path in ("requirements.txt","media-lock.txt"):
        specs.update(x.split()[0] for x in Path(__file__).with_name(path).read_text().splitlines() if "==" in x)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        print(json.dumps(dict(pool.map(query,sorted(specs))),indent=2))
