import tkinter as tk
from tkinter import filedialog,ttk,messagebox
import threading,library,observations,wan
from installer import WAN,install_wan
import json,sys,os,queue,subprocess,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from runtime import hardware,plan,chat,speak,tune,run_worker
from installer import install,CUDA,MEDIA,starter,needs_runtime,install_runtime

if len(sys.argv) in (3,4) and sys.argv[1]=="--verify":
    try:
        if len(sys.argv)==4: install_runtime(sys.argv[3])
        printout=chat(sys.argv[2],"What is two plus two?")
        Path("verification.json").write_text(json.dumps(printout))
    except Exception:
        import traceback
        Path("verification.log").write_text(traceback.format_exc())
    sys.exit()
home=Path.home()/"Low VRAM AI"
home.mkdir(exist_ok=True)
settings=home/"models.json"
cancel=threading.Event()
def save():
    temp=settings.with_suffix(".tmp")
    temp.write_text(json.dumps(models))
    temp.replace(settings)

try: models=json.loads(settings.read_text())
except (OSError,ValueError): models={}
jobs=ThreadPoolExecutor(1)
events=queue.Queue()
root=tk.Tk()
root.title("Low VRAM AI   /   Local workspace")
root.geometry("990x755")
root.minsize(940,665)
bg="#101824"
mint="#68e6c3"
root.configure(bg=bg)
style=ttk.Style(root)
style.theme_use("clam")
style.configure("TCombobox",background="#26384e",fieldbackground="#1d2b40",
                foreground="#ecf2ff",arrowcolor=mint,padding=5,bordercolor="#34445b")
style.map("TCombobox",fieldbackground=[("readonly","#1d2b40")],
          foreground=[("disabled","#8497b3"),("readonly","white")],
          selectbackground=[("readonly","#1d2b40")],selectforeground=[("readonly","white")])
root.option_add("*TCombobox*Listbox.background","#1d2b40")
root.option_add("*TCombobox*Listbox.foreground","white")
root.option_add("*TCombobox*Listbox.selectBackground","#2a6572")
style.configure("Horizontal.TProgressbar",background=mint,troughcolor="#223145",borderwidth=0)

def label(text,color="white",size=11):
    w=tk.Label(root,text=text,bg=bg,fg=color,font=("Segoe UI",size,"bold"))
    w.pack(anchor="w",padx=32,pady=5)
    return w
label("LOW VRAM AI      •      LOCAL STUDIO",mint,12)
status=label("Reading hardware…",size=12)
label("01    WORKLOAD                                      LOCAL MODEL",mint,10)
bar=tk.Frame(root,bg=bg)
bar.pack(fill="x",padx=32,pady=6)
mode=ttk.Combobox(bar,state="readonly",values=["Chat","Image","Remix","Video","Animate","Rank","Vision","Transcribe","Speech","Wan"],width=15,font=("Segoe UI",12))
mode.current(0)
mode.pack(side="left")
path=tk.StringVar()
display_name=tk.StringVar()
def path_label(*args):
    display_name.set(Path(path.get()).name if path.get() else "No model selected")
path.trace_add("write",path_label)
def refresh(*_):
    kind=mode.get()
    path.set(models.get(kind,""))
    if "controls" in globals():
        allowed={"Size":("Video","Image","Wan","Animate"),"Seed":("Image","Remix","Video","Animate","Wan"),
                 "Frames":("Video","Animate"),"FPS":("Video","Animate","Wan"),"Cache":("Chat",)}
        for key,item in controls.items():
            item.configure(state="readonly" if kind in allowed[key] else "disabled")
    helptext.config(text=dict(Chat="Choose a trusted Qwen2 or Llama GGUF. Automatic context and layer budget",
        Image="Select an SD 1.5 FP16 Diffusers folder • 384 × 384",
        Remix="SD 1.5 folder • choose the source image when queuing",
        Video="Experimental • SD 1.5 folder + Lightning 2-step adapter • default 16 frames",
        Rank="OpenCLIP ViT-B-32 safetensors • enter comma-separated labels",
        Animate="SD 1.5 folder • choose Lightning adapter and then a reference image",
        Vision="SmolVLM folder • enter a question, then choose a picture",
        Transcribe="Whisper Tiny English folder • audio up to 30 minutes • TXT + segment SRT",
        Wan="Experimental Wan 2.1 • 17 frames • 24 steps • select the local component folder",
        Speech="Windows system voice • no model file required")[kind])
def browse():
    kind=mode.get()
    if kind=="Speech":
        events.put("Speech uses the installed Windows voice.")
        return
    chosen=filedialog.askdirectory() if kind in ("Image","Remix","Video","Animate","Vision","Transcribe","Wan") else filedialog.askopenfilename()
    if chosen:
        models[kind]=chosen
        save()
        refresh()
def button(parent,text,cmd):
    primary=text in ("Queue job","Install","Get starter chat model • 491 MB")
    return tk.Button(parent,text=text,command=cmd,bg=mint if primary else "#23364b",
        fg=bg if primary else ("#ffc1ad" if text=="Cancel active" else "#b4edf1"),
        relief="flat",cursor="hand2",activebackground="#8ff3d7",padx=12,pady=6,font=("Segoe UI",10,"bold"))
button(bar,"Browse",browse).pack(side="right")
tk.Label(bar,textvariable=display_name,bg="#1d2b40",fg="white",font=("Segoe UI",11),anchor="w",padx=10).pack(side="left",expand=True,fill="x",padx=10,ipady=5)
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
def run(kind,model,text,source,reference,device,advanced):
    cancel.clear()
    events.put(("busy",True))
    events.put("Running "+kind)
    try:
        dest=Path(models.get("output",home))/str(time.time_ns())
        if kind=="Chat":
            cfg=plan(model,device)
            events.put(f"{cfg['architecture']} • {cfg['context']} context • estimated {cfg['kv']} MiB FP16 cache")
            events.put("You • "+text)
            answer=chat(model,text,backend=device,cancel=cancel,kv=advanced["Cache"],
                        stream_text=lambda token:events.put(("token",token)))
            events.put("")
            events.put(f"{answer['backend'].upper()} • {answer['gpu_layers']} GPU layers • batch {answer['batch']}")
            for warning in answer["recovery"]: events.put(warning)
            events.put(str(answer["tokens_per_s"])+" tokens/s")
        elif kind=="Tune":
            results=tune(model,device,cancel,advanced["Objective"])
            events.put("Profile saved • "+str([(x["batch"],x["wall_s"]) for x in results])+" (batch, seconds)")
        elif kind=="Speech": events.put(("file",Path(speak(text,dest.with_suffix(".wav")))))
        else:
            python=str(MEDIA/"Scripts/python.exe") if (MEDIA/"ready").exists() else models.get("worker")
            if not python: raise ValueError("Click Install media to set up the optional backend.")
            if kind=="Wan":
                w,h=map(int,advanced["Size"].split("x"))
                output=dest.with_suffix(".mp4")
                events.put("Wan 2.1 • loading text encoder and video model")
                metrics=wan.render(WAN/"sd-cli.exe",model,python,text,output,width=w,height=h,
                    seed=int(advanced["Seed"]),fps=int(advanced["FPS"]),steps=24,cancel=cancel)
                events.put(f"{metrics['seconds']} s • {metrics['device_MiB']} MiB device usage")
                events.put(("file",output))
                return
            output=dest.with_suffix(".mp4" if kind in ("Video","Animate") else ".png")
            worker=Path(__file__).with_name("media.py")
            cmd=[python,"-I",str(worker),kind,model,text,str(output),"--steps","2" if kind in ("Video","Animate") else "12"]
            if kind in ("Image","Video","Animate","Remix"):
                cmd.extend(["--seed",advanced["Seed"]])
            if kind in ("Image","Video","Animate"):
                w,h=advanced["Size"].split("x")
                cmd.extend(["--width",w,"--height",h])
            if kind in ("Video","Animate"):
                cmd.extend(["--fps",advanced["FPS"],"--frames",advanced["Frames"]])
            if source: cmd.extend(["--input",source])
            if reference: cmd.extend(["--reference",reference])
            w,h=map(int,advanced["Size"].split("x"))
            frames=int(advanced["Frames"]) if kind in ("Video","Animate") else 1
            guess=observations.estimate(kind,"offload",w,h,frames)
            events.put(f"Estimated GPU budget • {guess} MiB including margin")
            text=run_worker(cmd,kind,lambda failure:events.put(
                f"CUDA memory exhausted at {failure['peak_mib']} MiB peak • retrying sequential offload"),cancel=cancel,progress=events.put)
            lines=[line for line in text.splitlines() if not line.startswith("STAGE ")]
            readings=json.loads(lines[-1])
            observations.observe(readings)
            stats=readings["phase_elapsed_s_peak_allocated_MiB"]
            events.put(f"Finished • {stats['finished'][0]} s • {max(x[1] for x in stats.values())} MiB peak allocated")
            if kind in ("Rank","Vision","Transcribe"):
                answer="\n".join(lines[:-1])
                dest.with_suffix(".txt").write_text(answer,encoding="utf8")
                events.put(answer)
            else: events.put(("file",output))
    except Exception as e: events.put("Stopped • "+str(e))
    finally: events.put(("busy",False))
def ensure_runtime():
    if not needs_runtime(): return True
    if not messagebox.askyesno("Visual C++ support required",
        "Download the verified Microsoft runtime files from the msvc-runtime package on PyPI (2.1 MB)? This installs only for Low VRAM AI."):
        return False
    def repair():
        try:
            install_runtime()
            events.put("Visual C++ support installed")
        except Exception as e: events.put("Runtime setup failed • "+str(e))
    jobs.submit(repair)
    return True

def enqueue(optimize=False):
    kind="Tune" if optimize else mode.get()
    if kind not in ("Chat","Tune","Speech") and not (MEDIA/"ready").exists() and not models.get("worker"):
        events.put("Install media first, then queue this job again.")
        install_click("Media")
        return
    if kind!="Speech" and not ensure_runtime(): return
    if optimize and mode.get()!="Chat":
        events.put("Select Chat and choose a GGUF before tuning.")
        return
    if kind!="Speech" and not path.get():
        events.put("Choose a local model with Browse first.")
        return
    reference=""
    source=""
    if kind=="Wan" and not (WAN/"sd-cli.exe").is_file():
        if not messagebox.askyesno("Wan engine","Download 33 MB of stable-diffusion.cpp Vulkan binaries from GitHub for this account?"): return
        def prepare():
            cancel.clear()
            try: install_wan(events.put,cancel)
            except Exception as error: events.put("Wan setup failed • "+str(error))
        jobs.submit(prepare)
    if kind in ("Rank","Remix","Video","Animate","Vision","Transcribe"):
        source=models.get("adapter","") if kind in ("Video","Animate") else ""
        if not source or not Path(source).is_file(): source=filedialog.askopenfilename()
        if not source: return
        if kind=="Animate":
            reference=filedialog.askopenfilename(title="Select reference image")
            if not reference: return
    events.put("Queued "+kind)
    options={k:v.get() for k,v in controls.items()}
    options["Objective"]=objective.get()
    if options["Size"]=="Auto": options["Size"]="384x384" if kind=="Image" else ("448x256" if kind=="Wan" else "512x512")
    jobs.submit(run,kind,path.get(),prompt.get("1.0","end").strip(),source,reference,device.get(),options)
def install_click(kind):
    if not ensure_runtime(): return
    size="770 MB download, 3 GiB free space" if kind=="CUDA" else "several GB download, 14 GiB free space"
    if not messagebox.askyesno("Install "+kind, "Download from GitHub"+(" and Python package indexes" if kind=="Media" else "")+
        "?\n"+size+". Per-user installation. No model weights included."):
        return
    def task():
        cancel.clear()
        try: install(kind,events.put,cancel=cancel)
        except Exception as e: events.put("Setup stopped • "+str(e))
    events.put(kind+" setup queued")
    jobs.submit(task)
def export_hardware():
    from tkinter.filedialog import asksaveasfilename
    dest=asksaveasfilename(title="Save local hardware report",defaultextension=".json",initialfile="hardware.json")
    if dest:
        Path(dest).write_text(json.dumps(dict(hardware_MiB=hardware(),cuda_installed=CUDA.exists(),
            media_installed=(MEDIA/"ready").exists()),indent=2))
        events.put("Saved hardware details locally. Review before sharing.")

def catalog():
    panel=tk.Toplevel(root)
    panel.title("Model library")
    panel.configure(bg=bg)
    panel.transient(root)
    tk.Label(panel,text="MODELS   /   LOCAL STORAGE",bg=bg,fg=mint,font=("Segoe UI",13,"bold")).pack(pady=14)
    def pick(key):
        record=library.specs(key)
        if not messagebox.askyesno("Install model",f"Verify cached files and download missing components from Hugging Face? Up to {record['size']/1e6:.0f} MB. Review the listed license before use.",parent=panel): return
        panel.destroy()
        folder=models.get("output",home)
        def task():
            cancel.clear()
            try:
                paths=library.acquire(key,folder,events.put,cancel)
                events.put(paths)
            except Exception as e: events.put("Library • "+str(e))
        events.put("Queued "+record["name"])
        jobs.submit(task)
    for key in library.NAMES:
        e=library.specs(key)
        frame=tk.Frame(panel,bg="#1d2b40")
        frame.pack(fill="x",padx=18,pady=4)
        button(frame,"Install",lambda k=key:pick(k)).pack(side="right",padx=12)
        title=e["name"]+"   /   "+", ".join(e["tasks"])
        tk.Label(frame,text=title,font=("Segoe UI",11,"bold"),bg="#1d2b40",fg="white").pack(anchor="w",padx=14,pady=3)
        text=f"{e['precision']}  •  {e['size']/1e6:.0f} MB storage  •  Est. {e['vram']} GiB VRAM / {e['ram']} GiB RAM"
        text+="\n"+e["repo"]+"  •  "+e["license"]
        if key=="motion": text+="\nIncludes SD 1.5 • experimental motion"
        tk.Label(frame,text=text,bg="#1d2b40",fg="#bdd2e1",justify="left").pack(anchor="w",padx=14,pady=5)
    tk.Label(panel,text="Media models need Install media. Use Browse to import existing files.",bg=bg,fg="white").pack(pady=12)

latest=[]
def open_last():
    if latest and latest[-1].is_file(): os.startfile(latest[-1])
    else: events.put("Generate a file to preview it here.")
advanced=tk.Frame(root,bg=bg)
advanced.pack(fill="x",padx=32,pady=6)
controls={}
for key,values in {"Size":["Auto","384x384","512x512","512x320","320x512"],"Seed":["42","7","123","2026"],
                   "Frames":["16","8"],"FPS":["4","8","12"],"Cache":["f16","q8_0"]}.items():
    tk.Label(advanced,text=key,bg=bg,fg="#a9bcd1").pack(side="left",padx=4)
    item=ttk.Combobox(advanced,state="readonly",values=values,width=max(len(x) for x in values)+1)
    item.current(0)
    item.pack(side="left",padx=4)
    controls[key]=item
button(advanced,"Model library",catalog).pack(side="right")
button(advanced,"Cancel active",lambda:cancel.set()).pack(side="right",padx=6)
row=tk.Frame(root,bg=bg)
row.pack(fill="x",padx=32,pady=8)
for name,cmd in [("Queue job",enqueue),("Preview",open_last),("Outputs",lambda:os.startfile(models.get("output",home))),("Install CUDA",lambda:install_click("CUDA")),("Install media",lambda:install_click("Media")),("Tune chat",lambda:enqueue(True)),("Setup",lambda:welcome())]:
    button(row,name,cmd).pack(side="left",padx=3)
device=ttk.Combobox(row,state="readonly",values=["auto","cpu","cuda"],width=7)
device.current(0)
device.pack(side="right",padx=3)
switches=tk.Frame(root,bg=bg)
switches.pack(fill="x",padx=32,pady=3)
tk.Label(switches,text="02    SESSION LOG",fg=mint,bg=bg,font=("Segoe UI",10,"bold")).pack(side="left")
objective=ttk.Combobox(switches,state="readonly",values=["speed","memory","balanced"],width=10)
objective.current(0)
objective.pack(side="right")
tk.Label(switches,text="Chat tuning objective",fg="white",bg=bg).pack(side="right",padx=6)
refresh()
meter=ttk.Progressbar(root,mode="indeterminate",length=240)
meter.pack(fill="x",padx=32,pady=4)
log=box(8)
log.insert("end","Ready • Select a workload and browse for your local weights.\n")
log.insert("end",("CUDA installed" if CUDA.exists() else "CPU ready • Install CUDA for NVIDIA chat")+
    (" • Media installed" if (MEDIA/"ready").exists() else " • Install media for vision, diffusion and transcription")+"\n")
def tick():
    while not events.empty():
        event=events.get()
        if isinstance(event,tuple) and event[0]=="busy":
            if event[1]: meter.start(15)
            else: meter.stop()
            continue
        if isinstance(event,tuple) and event[0]=="file":
            latest.append(event[1])
            event="Saved • "+event[1].name
        if isinstance(event,tuple):
            log.insert("end",event[1])
            log.see("end")
            continue
        if isinstance(event,dict):
            models.update(event)
            save()
            mode.set(next(iter(event)))
            refresh()
            event="Model verified and selected • "+mode.get()
        if isinstance(event,Path):
            models["Chat"]=str(event)
            save()
            mode.set("Chat")
            refresh()
            event="Verified Qwen model ready • click Queue job"
        log.insert("end",event+"\n")
        log.see("end")
    root.after(150,tick)
readings=queue.SimpleQueue()
def monitor():
    if not readings.empty():
        h=readings.get()
        status.config(text=f"{h['gpu']}    /    {h['free']} MiB VRAM free    /    {h['available']} MiB RAM free")
    threading.Thread(target=lambda:readings.put(hardware()),daemon=True).start()
    root.after(2500,monitor)
tick()
readings.put(hardware())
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
            save()
            location.config(text=folder)
    button(dialog,"Save local hardware report",export_hardware).pack(pady=6)
    def download():
        if not messagebox.askyesno("Download starter model",
            "Download Qwen2.5 0.5B Instruct Q4_K_M from Hugging Face? 491 MB, Apache 2.0. Small models can produce inaccurate answers.",parent=dialog): return
        choose(None)
        def task():
            cancel.clear()
            try: events.put(starter(models.get("output",home),events.put,cancel))
            except Exception as e: events.put("Download failed • "+str(e))
        events.put("Downloading Qwen…")
        jobs.submit(task)
    def choose(kind):
        dialog.destroy()
        if kind: install_click(kind)
        if not settings.exists(): save()
    for text,color in [("Start with a local model",mint),
        ("CPU chat and Windows speech are ready. You can add NVIDIA support now or later.", "white"),
        (status.cget("text"),mint),
        ("Browse for local weights or get Qwen for chat. Media requires NVIDIA and separate model files.", "white"),
        ("Media models • SD 1.5, AnimateDiff-Lightning, SmolVLM and Whisper Tiny English", "white")]:
        tk.Label(dialog,text=text,bg=bg,fg=color,font=("Segoe UI",11)).pack(padx=24,pady=8)
    if needs_runtime(): button(dialog,"Install Visual C++ support • 2.1 MB",ensure_runtime).pack(pady=4)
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
