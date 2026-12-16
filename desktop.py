import tkinter as tk
from tkinter import filedialog,ttk,messagebox
import json,sys,os,queue,subprocess,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from runtime import hardware,plan,chat,speak,tune,reservation
from installer import install,CUDA,MEDIA,starter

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
root.geometry("910x730")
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
mode=ttk.Combobox(bar,state="readonly",values=["Chat","Image","Remix","Video","Animate","Rank","Vision","Transcribe","Speech"],width=15,font=("Segoe UI",12))
mode.current(0)
mode.pack(side="left")
path=tk.StringVar()
def refresh(*_):
    kind=mode.get()
    path.set(models.get(kind,""))
    helptext.config(text=dict(Chat="Choose a trusted Qwen2 or Llama GGUF. Automatic context and layer budget",
        Image="Select an SD 1.5 FP16 Diffusers folder • 384 × 384",
        Remix="SD 1.5 folder • choose the source image when queuing",
        Video="Experimental • SD 1.5 folder + Lightning 2-step adapter • 16 frames",
        Rank="OpenCLIP ViT-B-32 safetensors • enter comma-separated labels",
        Animate="SD 1.5 folder • choose Lightning adapter and then a reference image",
        Vision="SmolVLM folder • enter a question, then choose a picture",
        Transcribe="Whisper Tiny English folder • choose a 16-bit PCM WAV up to 30 seconds",
        Speech="Windows system voice • no model file required")[kind])
def browse():
    kind=mode.get()
    if kind=="Speech": return
    chosen=filedialog.askdirectory() if kind in ("Image","Remix","Video","Animate","Vision","Transcribe") else filedialog.askopenfilename()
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
def run(kind,model,text,source,reference,device):
    events.put("Running "+kind)
    try:
        dest=Path(models.get("output",home))/str(time.time_ns())
        if kind=="Chat":
            events.put(str(plan(model)))
            answer=chat(model,text,backend=device)
            events.put(f"{answer['backend'].upper()} • {answer['gpu_layers']} GPU layers • batch {answer['batch']}")
            for warning in answer["recovery"]: events.put(warning)
            events.put(answer["text"]+"\n"+str(answer["tokens_per_s"])+" tokens/s")
        elif kind=="Tune":
            results=tune(model,device)
            events.put("Profile saved • "+str([(x["batch"],x["wall_s"]) for x in results])+" (batch, seconds)")
        elif kind=="Speech": events.put(speak(text,dest.with_suffix(".wav")))
        else:
            python=str(MEDIA/"Scripts/python.exe") if (MEDIA/"ready").exists() else models.get("worker")
            if not python: raise ValueError("Click Install media to set up the optional backend.")
            output=dest.with_suffix(".mp4" if kind in ("Video","Animate") else ".png")
            worker=Path(__file__).with_name("media.py")
            cmd=[python,"-I",str(worker),kind,model,text,str(output),"--steps","2" if kind in ("Video","Animate") else "12"]
            if source: cmd.extend(["--input",source])
            if reference: cmd.extend(["--reference",reference])
            with reservation():
                result=subprocess.run(cmd,capture_output=True,text=True,creationflags=0x08000000)
                if result.returncode and "out of memory" in result.stderr.lower() and kind in ("Image","Remix","Video","Animate"):
                    events.put("GPU memory exhausted • retrying with sequential CPU offload")
                    result=subprocess.run(cmd+["--policy","sequential"],capture_output=True,text=True,creationflags=0x08000000)
            if result.returncode: raise RuntimeError(result.stderr[-900:])
            events.put(result.stdout+("" if kind in ("Rank","Vision","Transcribe") else str(output)))
    except Exception as e: events.put("Stopped • "+str(e))
def enqueue(optimize=False):
    kind="Tune" if optimize else mode.get()
    if optimize and mode.get()!="Chat":
        events.put("Select Chat and choose a GGUF before tuning.")
        return
    if kind!="Speech" and not path.get():
        events.put("Choose a local model with Browse first.")
        return
    reference=""
    source=""
    if kind in ("Rank","Remix","Video","Animate","Vision","Transcribe"):
        source=filedialog.askopenfilename()
        if not source: return
        if kind=="Animate":
            reference=filedialog.askopenfilename(title="Select reference image")
            if not reference: return
    events.put("Queued "+kind)
    jobs.submit(run,kind,path.get(),prompt.get("1.0","end").strip(),source,reference,device.get())
def install_click(kind):
    size="770 MB download, 3 GiB free space" if kind=="CUDA" else "several GB download, 14 GiB free space"
    if not messagebox.askyesno("Install "+kind, "Download from GitHub"+(" and Python package indexes" if kind=="Media" else "")+
        "?\n"+size+". Per-user installation. No model weights included."):
        return
    def task():
        try: install(kind,events.put)
        except Exception as e: events.put("Setup stopped • "+str(e))
    events.put(kind+" setup queued")
    jobs.submit(task)
row=tk.Frame(root,bg=bg)
row.pack(fill="x",padx=32,pady=8)
for name,cmd in [("Queue job",enqueue),("Open outputs",lambda:os.startfile(models.get("output",home))),("Install CUDA",lambda:install_click("CUDA")),("Install media",lambda:install_click("Media")),("Tune chat",lambda:enqueue(True)),("Setup",lambda:welcome())]:
    button(row,name,cmd).pack(side="left",padx=3)
device=ttk.Combobox(row,state="readonly",values=["auto","cpu","cuda"],width=7)
device.current(0)
device.pack(side="right",padx=3)
label("02    SESSION LOG",mint,10)
log=box(9)
log.insert("end","Ready • Select a workload and browse for your local weights.\n")
log.insert("end",("CUDA installed" if CUDA.exists() else "CPU ready • Install CUDA for NVIDIA chat")+
    (" • Media installed" if (MEDIA/"ready").exists() else " • Install media for vision, diffusion and transcription")+"\n")
def tick():
    while not events.empty():
        event=events.get()
        if isinstance(event,Path):
            models["Chat"]=str(event)
            settings.write_text(json.dumps(models))
            mode.set("Chat")
            refresh()
            event="Verified Qwen model ready • click Queue job"
        log.insert("end",event+"\n")
        log.see("end")
    root.after(150,tick)
def monitor():
    h=hardware()
    status.config(text=f"{h['gpu']}    /    {h['free']} MiB VRAM free    /    {h['available']} MiB RAM free")
    root.after(3000,monitor)
tick()
monitor()
def welcome():
    dialog=tk.Toplevel(root)
    dialog.title("Set up Low VRAM AI")
    dialog.configure(bg=bg)
    dialog.transient(root)
    dialog.grab_set()
    def storage():
        folder=filedialog.askdirectory(parent=dialog,title="Choose output and starter model folder")
        if folder:
            models["output"]=folder
            settings.write_text(json.dumps(models))
            location.config(text=folder)
    def download():
        if not messagebox.askyesno("Download starter model",
            "Download Qwen2.5 0.5B Instruct Q4_K_M from Hugging Face? 491 MB, Apache 2.0. Small models can produce inaccurate answers.",parent=dialog): return
        choose(None)
        def task():
            try: events.put(starter(models.get("output",home),events.put))
            except Exception as e: events.put("Download failed • "+str(e))
        events.put("Downloading Qwen…")
        jobs.submit(task)
    def choose(kind):
        dialog.destroy()
        if kind: install_click(kind)
        if not settings.exists(): settings.write_text("{}")
    for text,color in [("Start with a local model",mint),
        ("CPU chat and Windows speech are ready. You can add NVIDIA support now or later.", "white"),
        (status.cget("text"),mint),
        ("Browse for local weights or get Qwen for chat. Media requires NVIDIA and separate model files.", "white"),
        ("Media models • SD 1.5, AnimateDiff-Lightning, SmolVLM and Whisper Tiny English", "white")]:
        tk.Label(dialog,text=text,bg=bg,fg=color,font=("Segoe UI",11)).pack(padx=24,pady=8)
    location=tk.Label(dialog,text=models.get("output",str(home)),bg=bg,fg="white")
    location.pack()
    button(dialog,"Choose output and model folder",storage).pack(pady=5)
    button(dialog,"Get starter chat model • 491 MB",download).pack(pady=5)
    for title,kind in [("Use CPU and speech",None),("Install NVIDIA chat","CUDA"),("Install media and vision","Media")]:
        button(dialog,title,lambda k=kind:choose(k)).pack(pady=5,padx=24,fill="x")
    dialog.protocol("WM_DELETE_WINDOW",lambda:choose(None))
if not settings.exists() and "--capture" not in sys.argv:
    root.after(300,welcome)
if "--capture" in sys.argv:
    def capture():
        from PIL import ImageGrab
        ImageGrab.grab(window=root.winfo_id()).save("desktop.png")
        root.destroy()
    root.after(1800,capture)
root.mainloop()
