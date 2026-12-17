"""Real CUDA allocator regression using the same limit on both attempts."""
import hashlib,json,sys,time
from pathlib import Path
from installer import MEDIA
from runtime import run_worker

def check(model,output,limit):
    failures=[]
    worker=Path(__file__).with_name("media.py")
    prompt="a small red lighthouse on a rocky island, blue ocean, watercolor illustration"
    cmd=[MEDIA/"Scripts/python.exe","-I",worker,"Image",model,prompt,output,
         "--limit-mib",str(limit),"--steps","12","--size","384"]
    start=time.monotonic()
    result=run_worker(cmd,"Image",failures.append)
    stats=json.loads(result.strip().splitlines()[-1])
    assert len(failures)==1 and stats["policy"]=="sequential"
    digest=hashlib.sha256(Path(output).read_bytes()).hexdigest()
    elapsed=round(time.monotonic()-start,3)
    baseline_file=Path(output).with_suffix(".baseline.png")
    original=cmd[:6]+[str(baseline_file)]+cmd[9:]
    ref=run_worker(original,"Image")
    assert json.loads(ref.strip().splitlines()[-1])["policy"]=="offload"
    baseline=hashlib.sha256(baseline_file.read_bytes()).hexdigest()
    failure=failures[0]
    failure.pop("message",None)
    print(json.dumps(dict(first_attempt=failure,retry=stats,seconds=elapsed,baseline_sha256=baseline,
                          sha256=digest,equals_baseline=digest==baseline),indent=2))

if __name__=="__main__": check(*sys.argv[1:])
