"""Warmup plus repeated SD 1.5 tensor allocation and image equality study."""
from pathlib import Path
import time,sys,hashlib,json,statistics
from installer import MEDIA
from runtime import run_worker
import subprocess,psutil,threading

def measure(model,workdir,dest):
    results=[]
    prompt="a small red lighthouse on a rocky island, blue ocean, watercolor illustration"
    for i in range(4):
        modes=["resident","offload","sequential"]
        for mode in modes[i%3:]+modes[:i%3]:
            out=workdir/f"sd-{i}-{mode}.png"
            cmd=[MEDIA/"Scripts/python.exe","-I",Path(__file__).with_name("media.py"),
                 "Image",model,prompt,out,"--steps","12","--size","384","--policy",mode]
            start=time.monotonic()
            with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as child:
                parent=psutil.Process(child.pid)
                peak=0
                while child.poll() is None:
                    try: peak=max(peak,sum(p.memory_info().rss for p in [parent]+parent.children(recursive=True))//1048576)
                    except psutil.Error: pass
                    time.sleep(.15)
                text,err=child.communicate()
                if child.returncode: raise RuntimeError(err[-800:])
            data=json.loads(text.strip().splitlines()[-1])
            phases=data["phase_elapsed_s_peak_allocated_MiB"]
            record=dict(repeat=i,warmup=i==0,policy=mode,
                        wall_s=round(time.monotonic()-start,3),rss_MiB=peak,
                        peak_allocated_MiB=max(x[1] for x in phases.values()),
                        phases=phases,sha256=hashlib.sha256(out.read_bytes()).hexdigest())
            print(record,flush=True)
            results.append(record)
            dest.write_text(json.dumps(results,indent=2))

if __name__=="__main__": measure(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
