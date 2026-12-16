"""Compare equal prompts on CPU and CUDA. Run on an otherwise idle GPU."""
import json, sys, threading, time
import psutil
if __package__: from .runtime import chat,hardware
else: from runtime import chat,hardware

def measure(model,device,batch):
    host=hardware()
    peak=dict(process_tree_rss_MiB=0,device_used_MiB=0,samples=0)
    done=threading.Event()
    def monitor():
        root=psutil.Process()
        while not done.is_set():
            h=hardware()
            peak["device_used_MiB"]=max(peak["device_used_MiB"],h["vram"]-h["free"])
            total=0
            for process in [root]+root.children(recursive=True):
                try: total+=process.memory_info().rss
                except psutil.Error: pass
            peak["process_tree_rss_MiB"]=max(peak["process_tree_rss_MiB"],total//2**20)
            peak["samples"]+=1
            done.wait(.1)
    thread=threading.Thread(target=monitor)
    thread.start()
    try:
        started=time.perf_counter()
        result=chat(model,"Describe the water cycle in three short sentences.",batch,device)
        result["end_to_end_s"]=round(time.perf_counter()-started,3)
    finally:
        done.set()
        thread.join()
    return dict(before=host,peak=peak,**result)

def frontier(rows):
    def metrics(r):
        return (r["wall_s"],r["peak"]["device_used_MiB"],r["peak"]["process_tree_rss_MiB"])
    def dominates(a,b):
        return a!=b and all(x<=y for x,y in zip(a,b))
    return [i for i,b in enumerate(rows)
            if not any(dominates(metrics(a),metrics(b)) for a in rows)]

if __name__=="__main__":
    records=[measure(sys.argv[1],d,b) for b in (128,512) for d in ("cpu","cuda")]
    print(json.dumps(dict(trials=records,pareto_indices=frontier(records)),indent=2))
