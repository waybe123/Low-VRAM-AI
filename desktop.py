import tkinter as tk
from tkinter import filedialog,ttk
import json,sys,os,queue,subprocess,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from runtime import hardware,plan,chat,speak

if len(sys.argv)==3 and sys.argv[1]=="--verify":
    try:
        printout=chat(sys.argv[2],"What is two plus two?")
        Path("verification.json").write_text(json.dumps(printout))
    except Exception:
        import traceback
        Path("verification.log").write_text(traceback.format_exc())
    sys.exit()
home=Path.home()/"Low VRAM AI"
home.mkdir(exist_ok=True)
settings=home/"models.json"
try: models=json.loads(settings.read_text())
except (OSError,ValueError): models={}
jobs=ThreadPoolExecutor(1)
events=queue.Queue()
root=tk.Tk()
root.title("Low VRAM AI   /   Local workspace")
root.geometry("840x670")
bg="#101824"
mint="#68e6c3"
root.configure(bg=bg)
def label(text,color="white",size=11):
    w=tk.Label(root,text=text,bg=bg,fg=color,font=("Segoe UI",size,"bold"))
    w.pack(anchor="w",padx=32,pady=5)
    return w
label("LOW VRAM AI     /     LOCAL STUDIO",mint,12)
status=label("Reading hardware…",size=12)
label("01    WORKLOAD                                      LOCAL MODEL",mint,10)
bar=tk.Frame(root,bg=bg)
bar.pack(fill="x",padx=32,pady=6)
mode=ttk.Combobox(bar,state="readonly",values=["Chat","Image","Remix","Video","Rank","Speech"],width=15,font=("Segoe UI",12))
mode.current(0)
mode.pack(side="left")
path=tk.StringVar()
def refresh(*_):
    kind=mode.get()
    path.set(models.get(kind,""))
    helptext.config(text=dict(Chat="Choose a trusted Qwen2 or Llama GGUF. CPU inference • automatic context",
        Image="Select an SD 1.5 FP16 Diffusers folder • 384 × 384",
        Remix="SD 1.5 folder • choose the source image when queuing",
        Video="Experimental • SD 1.5 folder + Lightning 2-step adapter • 16 frames",
        Rank="OpenCLIP ViT-B-32 safetensors • enter comma-separated labels",
        Speech="Windows system voice • no model file required")[kind])
def browse():
    kind=mode.get()
    if kind=="Speech": return
    chosen=filedialog.askdirectory() if kind in ("Image","Remix","Video") else filedialog.askopenfilename()
    if chosen:
        models[kind]=chosen
        settings.write_text(json.dumps(models))
        refresh()
def button(parent,text,cmd):
    return tk.Button(parent,text=text,command=cmd,bg=mint,fg=bg,relief="flat",padx=16,pady=6,font=("Segoe UI",10,"bold"))
button(bar,"Browse",browse).pack(side="right")
ttk.Entry(bar,textvariable=path,state="readonly").pack(side="left",expand=True,fill="x",padx=10,ipady=5)
helptext=label("", "#a9bcd1")
mode.bind("<<ComboboxSelected>>",refresh)
refresh()
def box(height):
    w=tk.Text(root,height=height,bg="#1d2b40",fg="white",insertbackground=mint,wrap="word",
              relief="flat",padx=14,pady=10,font=("Segoe UI",11))
    w.pack(fill="both",expand=True,padx=32,pady=5)
    return w
prompt=box(3)
prompt.insert("1.0","Describe the water cycle in three short sentences.")
def run(kind,model,text,source):
    events.put("Running "+kind)
    try:
        dest=home/str(time.time_ns())
        if kind=="Chat":
            events.put(str(plan(model)))
            answer=chat(model,text)
            events.put(answer["text"]+"\n"+str(answer["tokens_per_s"])+" tokens/s")
        elif kind=="Speech": events.put(speak(text,dest.with_suffix(".wav")))
        else:
            python=models.get("worker")
            if not python: raise ValueError("Choose Media Python first. See README for setup.")
            output=dest.with_suffix(".mp4" if kind=="Video" else ".png")
            worker=Path(__file__).with_name("media.py")
            cmd=[python,str(worker),kind,model,text,str(output),"--steps","2" if kind=="Video" else "12"]
            if source: cmd.extend(["--input",source])
            result=subprocess.run(cmd,capture_output=True,text=True,creationflags=0x08000000)
            if result.returncode: raise RuntimeError(result.stderr[-900:])
            events.put(result.stdout+("" if kind=="Rank" else str(output)))
    except Exception as e: events.put("Stopped • "+str(e))
def enqueue():
    kind=mode.get()
    source=""
    if kind in ("Rank","Remix","Video"):
        source=filedialog.askopenfilename()
        if not source: return
    events.put("Queued "+kind)
    jobs.submit(run,kind,path.get(),prompt.get("1.0","end").strip(),source)
def setup():
    f=filedialog.askopenfilename(title="Select trusted media environment python.exe",filetypes=[("Python","python.exe")])
    if f:
        models["worker"]=f
        settings.write_text(json.dumps(models))
row=tk.Frame(root,bg=bg)
row.pack(fill="x",padx=32,pady=8)
for name,cmd in [("Queue job",enqueue),("Open outputs",lambda:os.startfile(home)),("Media Python",setup)]:
    button(row,name,cmd).pack(side="left",padx=3)
label("02    SESSION LOG",mint,10)
log=box(9)
log.insert("end","Ready • Select a workload and browse for your local weights.\n")
def tick():
    while not events.empty():
        log.insert("end",events.get()+"\n")
        log.see("end")
    root.after(150,tick)
def monitor():
    h=hardware()
    status.config(text=f"{h['gpu']}    /    {h['free']} MiB VRAM free    /    {h['available']} MiB RAM free")
    root.after(3000,monitor)
tick()
monitor()
if "--capture" in sys.argv:
    def capture():
        from PIL import ImageGrab
        ImageGrab.grab(window=root.winfo_id()).save("desktop.png")
        root.destroy()
    root.after(1800,capture)
root.mainloop()



