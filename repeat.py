"""One warm-up and three measured runs per policy. Alternate order to reduce bias."""
import csv,json,statistics,sys,time,subprocess,hashlib
from pathlib import Path
from runtime import hardware,chat,launch
from installer import CUDA,native_env

def benchmark(model,dest):
    import psutil,threading
    prompt="Describe the water cycle in three short sentences."
    rows=[]
    for iteration in range(4):
        modes=["upstream","auto","memory","speed"]
        for policy in (modes if iteration%2==0 else modes[::-1]):
            peak=[0,0]
            done=threading.Event()
            def sample():
                root=psutil.Process()
                while not done.is_set():
                    h=hardware()
                    peak[0]=max(peak[0],h["vram"]-h["free"])
                    try:
                        peak[1]=max(peak[1],sum(p.memory_info().rss for p in [root]+root.children(recursive=True))//1048576)
                    except psutil.Error: pass
                    done.wait(.1)
            t=threading.Thread(target=sample)
            t.start()
            start=time.perf_counter()
            try:
                if policy=="upstream":
                    import re,tempfile
                    with tempfile.TemporaryDirectory() as tmp:
                        f=Path(tmp)/"prompt.txt"
                        f.write_text(prompt)
                        p=subprocess.run([CUDA/"llama-completion.exe","-m",model,"-c","8192","-b","128","-ub","128",
                            "-ctk","f16","-ctv","f16","-t","6","-ngl","29","-n","128","--temp","0","-s","42",
                            "--verbosity","4","-cnv","-st","--no-display-prompt","-f",f],capture_output=True,
                            stdin=subprocess.DEVNULL,env=native_env(),text=True,check=True,timeout=120)
                        rate=float(re.search(r"common_perf_print:\s+eval time.*?([0-9.]+) tokens per second",p.stderr)[1])
                        answer=p.stdout.strip()
                else:
                    response=chat(model,prompt,512 if policy=="speed" else 128,
                        "auto" if policy=="auto" else "cuda",layer_limit=14 if policy=="memory" else None)
                    rate=response["tokens_per_s"]
                    answer=response["text"]
                    assert response["gpu_layers"]==(14 if policy=="memory" else 29)
                latency=round(time.perf_counter()-start,3)
            finally:
                done.set()
                t.join()
            rows.append(dict(policy=policy,repeat=iteration,warmup=iteration==0,
                wall_s=latency,decode_tps=rate,device_MiB=peak[0],rss_MiB=peak[1],
                output_sha256=hashlib.sha256(answer.encode()).hexdigest()))
            print(rows[-1],flush=True)
    summary={}
    for mode in modes:
        summary[mode]={}
        for metric in ("wall_s","decode_tps","device_MiB","rss_MiB"):
            v=[row[metric] for row in rows if row["policy"]==mode and not row["warmup"]]
            summary[mode][metric]=[min(v),statistics.median(v),max(v)]
    dest.with_suffix(".json").write_text(json.dumps(dict(min_median_max=summary,runs=rows),indent=2))
    with dest.with_suffix(".csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

if __name__=="__main__": benchmark(sys.argv[1],Path(sys.argv[2]))
