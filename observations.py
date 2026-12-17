"""Local allocation history. No model paths, prompt text or generated content."""
import sqlite3,statistics,json,time,math
from pathlib import Path
if __package__: from .installer import ROOT
else: from installer import ROOT

def initial(mode,policy,width=384,height=384,frames=1):
    # Fixed-model planning priors in MiB. SD 1.5 FP16 modules and CFG activations.
    pixels=width*height/(384*384)
    if mode=="Vision": return 512+math.ceil(480*pixels)
    if mode=="Rank": return 600
    if mode=="Transcribe": return 128
    if mode not in ("Image","Inpaint","Remix","Animate","Video"): raise ValueError("Unknown pipeline")
    video=mode in ("Video","Animate")
    weights={"resident":2638,"offload":1810,"sequential":430}[policy]
    if video: weights+=870 if policy!="sequential" else 200
    denoise=pixels*(180+frames*25 if video else 400)
    decode=pixels*(150 if policy!="resident" else 350)
    return math.ceil(weights+max(denoise,decode)+(160 if mode in ("Remix","Inpaint","Animate") else 0))

def calibrate(prior,history):
    ratios=[actual/base for base,actual in history if actual>0 and base>0]
    factor=max(.8,min(1.5,statistics.median(ratios))) if len(ratios)>=3 else 1
    return round(prior*factor)

def observe(data,database=None):
    path=Path(database or ROOT/"observations.db")
    path.parent.mkdir(exist_ok=True,parents=True)
    mode,policy=data["mode"],data["policy"]
    width,height=data["width"],data["height"]
    frames=data["frames"]
    base=initial(mode,policy,width,height,frames)
    phases=data["phase_elapsed_s_peak_allocated_MiB"]
    peak=max(x[1] for x in phases.values())
    db=sqlite3.connect(path,timeout=5)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS samples (created REAL,mode TEXT,policy TEXT,width INTEGER,height INTEGER,frames INTEGER,base INTEGER,estimate INTEGER,peak INTEGER,seconds REAL)")
            previous=db.execute("SELECT base,peak FROM samples WHERE mode=? AND policy=? AND width=? AND height=? AND frames=? ORDER BY created DESC LIMIT 30",(mode,policy,width,height,frames)).fetchall()
            prediction=calibrate(base,previous)
            db.execute("INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?,?)",
                (time.time(),mode,policy,width,height,frames,base,prediction,peak,phases["finished"][0]))
            return prediction,peak
    finally: db.close()

def estimate(mode,policy,width,height,frames,database=None):
    path=Path(database or ROOT/"observations.db")
    base=initial(mode,policy,width,height,frames)
    history=[]
    if path.exists():
        db=sqlite3.connect(path)
        try:
            history=db.execute("SELECT base,peak FROM samples WHERE mode=? AND policy=? AND width=? AND height=? AND frames=? ORDER BY created DESC LIMIT 30",(mode,policy,width,height,frames)).fetchall()
        finally: db.close()
    return math.ceil(calibrate(base,history)*1.15+256)

def errors(pairs):
    residuals=[p-a for p,a in pairs]
    return dict(n=len(pairs),mae_MiB=statistics.mean(map(abs,residuals)),
        mape_percent=statistics.mean(abs(p-a)/a for p,a in pairs)*100,
        under=sum(x<0 for x in residuals),over=sum(x>0 for x in residuals))
