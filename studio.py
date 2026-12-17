"""Desktop-only drawing tools. No worker dependencies."""
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image,ImageTk,ImageOps,ImageDraw
import math

BG="#0d1321"
PANEL="#172338"
MINT="#65e4c4"
MUTED="#9fb1cf"

def header(root):
    row=tk.Frame(root,bg=BG)
    row.pack(fill="x",padx=28,pady=(18,10))
    logo=tk.Canvas(row,width=54,height=50,highlightthickness=0,bg=BG)
    logo.pack(side="left",padx=(0,12))
    title=tk.Frame(row,bg=BG)
    title.pack(side="left")
    tk.Label(title,text="Low VRAM AI",fg="#f5f8ff",bg=BG,font=("Segoe UI",19,"bold")).pack(anchor="w")
    status=tk.Label(title,text="Reading hardware…",fg=MUTED,bg=BG,font=("Segoe UI",10))
    status.pack(anchor="w")
    state=tk.Label(row,text="●   Ready",bg="#153231",fg=MINT,padx=14,pady=7,font=("Segoe UI",10,"bold"))
    state.pack(side="right")
    graph,state.update_usage=gauges(row)
    graph.pack(side="right",padx=12)
    def animate(i=0):
        active=state["text"].endswith("Working")
        logo.delete("all")
        for j,col in enumerate(("#8c93ff","#8bc2fc",MINT,"#8bc2fc","#8c93ff")):
            h=(7,14,20,14,7)[j]+(4*math.sin(i*.38+j) if active else 0)
            x=7+10*j
            logo.create_line(x,25-h,x,25+h,width=6,capstyle="round",fill=col)
        root.after(50 if active else 350,animate,i+1)
    animate()
    return status,state

def edit_mask(root,filename,button):
    with Image.open(filename) as source:
        if source.width*source.height>24000000:
            raise ValueError("Use a source image below 24 megapixels.")
        image=ImageOps.exif_transpose(source).convert("RGB")
    window=tk.Toplevel(root)
    window.title("Mask editor")
    window.configure(bg=BG)
    window.transient(root)
    window.grab_set()
    tk.Label(window,text="Paint the area to replace     •     Right drag to erase",bg=BG,fg=MINT,
             font=("Segoe UI",12,"bold")).pack(pady=12)
    view=image.copy()
    view.thumbnail((min(900,root.winfo_screenwidth()-100),min(540,root.winfo_screenheight()-300)))
    w,h=view.size
    mask=Image.new("L",image.size,0)
    canvas=tk.Canvas(window,width=w,height=h,highlightthickness=0,cursor="crosshair")
    canvas.pack(padx=16)
    def redraw():
        overlay=Image.blend(view,Image.new("RGB",view.size,"#42ffd9"),.55)
        canvas.photo=ImageTk.PhotoImage(Image.composite(overlay,view,mask.resize(view.size)))
        canvas.delete("all")
        canvas.create_image(0,0,image=canvas.photo,anchor="nw")
    redraw()
    bar=tk.Frame(window,bg=BG)
    bar.pack(padx=14,pady=12)
    radius=tk.Scale(bar,from_=2,to=80,orient="horizontal",label="Brush",bg=BG,fg="white",
                    troughcolor=PANEL,highlightthickness=0)
    radius.set(20)
    radius.pack(side="left")
    last=None
    def paint(e,color,start):
        nonlocal last
        x,y=int(e.x*image.width/w),int(e.y*image.height/h)
        r=round(radius.get()*image.width/w)
        d=ImageDraw.Draw(mask)
        if not start and last: d.line([last,(x,y)],fill=color,width=r*2)
        d.ellipse((x-r,y-r,x+r,y+r),fill=color)
        last=x,y
        redraw()
    for n,color in ((1,255),(3,0)):
        canvas.bind(f"<Button-{n}>",lambda e,c=color:paint(e,c,True))
        canvas.bind(f"<B{n}-Motion>",lambda e,c=color:paint(e,c,False))
    result=[]
    def clear():
        mask.paste(0,(0,0,*mask.size))
        redraw()
    def load():
        path=filedialog.askopenfilename(parent=window,title="White replaces, black preserves")
        if not path: return
        try:
            with Image.open(path) as f:
                if f.size!=mask.size: raise ValueError("Mask must match source dimensions")
                mask.paste(f.convert("L").point(lambda x:255 if x>=128 else 0))
            redraw()
        except (ValueError,OSError) as exc: messagebox.showerror("Mask",str(exc),parent=window)
    def accept():
        if not mask.getbbox():
            messagebox.showinfo("Mask","Paint an area first.",parent=window)
            return
        result.append(mask)
        window.destroy()
    for text,fn in (("Import mask",load),("Clear",clear),("Apply mask",accept)):
        button(bar,text,fn).pack(side="left",padx=5)
    window.bind("<Escape>",lambda e:window.destroy())
    root.wait_window(window)
    return result[0] if result else None

def navigation(root,select):
    panel=tk.Frame(root,bg="#121d31",width=188)
    panel.pack(side="left",fill="y",padx=(14,0),pady=(4,16))
    panel.pack_propagate(False)
    compact=root.winfo_screenheight()<850
    buttons={}
    for title,choices in [
        ("LANGUAGE",[("Chat","Chat"),("Vision","Visual chat"),("Rank","Image ranking")]),
        ("IMAGES",[("Image","Generate"),("Remix","Remix"),("Inpaint","Inpaint")]),
        ("MOTION",[("Video","Text to video"),("Animate","Animate image"),("Wan","Wan 2.1")]),
        ("AUDIO",[("Speech","Read aloud"),("Transcribe","Transcribe")])]:
        tk.Label(panel,text=title,fg="#98aaca",bg=panel["bg"],font=("Segoe UI",9,"bold")).pack(anchor="w",padx=16,pady=(9 if compact else 16,4))
        for key,name in choices:
            b=tk.Button(panel,text="    "+name,anchor="w",relief="flat",borderwidth=0,
                activeforeground=MINT,activebackground="#233a50",cursor="hand2",
                font=("Segoe UI",10,"bold"),command=lambda k=key:select(k))
            b.pack(fill="x",padx=8,pady=1,ipady=2 if compact else 5)
            buttons[key]=b
    def highlight(key):
        for name,b in buttons.items():
            b.configure(fg=MINT if key==name else "#d0dcef",bg="#1c4146" if key==name else panel["bg"])
    return highlight

def gauges(root):
    area=tk.Canvas(root,bg=BG,height=32,width=300,highlightthickness=0)
    targets=[0.,0.]
    previous=[0.,0.]
    def update(h):
        for j,(total,free) in enumerate([("vram","free"),("total","available")]):
            targets[j]=1-h[free]/h[total] if h[total] else 0
    def draw():
        area.delete("all")
        moving=False
        for j,(name,tint) in enumerate([("VRAM","#64e6c2"),("RAM","#9c9aff")]):
            x=150*j
            diff=targets[j]-previous[j]
            moving|=abs(diff)>.003
            previous[j]+=diff*.3
            area.create_text(x,7,text=name,anchor="w",fill=MUTED,font=("Segoe UI",8,"bold"))
            area.create_text(x+126,7,text=f"{previous[j]:.0%} used",anchor="e",fill="#e2ecff",font=("Segoe UI",8))
            area.create_rectangle(x,21,x+126,26,fill="#26364d",outline="")
            area.create_rectangle(x,21,x+126*previous[j],26,fill=tint,outline="")
        area.after(40 if moving else 400,draw)
    draw()
    return area,update

def preview(root,path,python,button):
    """Play a generated short clip in memory. No extra copies on disk."""
    import os,queue,threading,subprocess
    if path.suffix.lower() not in (".mp4",".png"):
        os.startfile(path)
        return
    win=tk.Toplevel(root)
    win.configure(bg=BG)
    win.title("Output preview")
    screen=tk.Label(win,text="Opening output…",fg=MINT,bg=BG)
    screen.pack(padx=14,pady=14)
    bar=tk.Frame(win,bg=BG)
    bar.pack(pady=(0,14))
    button(bar,"Open file",lambda:os.startfile(path)).pack(side="right",padx=5)
    win.bind("<Escape>",lambda e:win.destroy())
    if path.suffix.lower()==".png":
        with Image.open(path) as source:
            source.thumbnail((880,560))
            screen.photo=ImageTk.PhotoImage(source)
        screen.configure(image=screen.photo,text="")
        return
    decoded=queue.Queue()
    def load():
        try:
            tool=subprocess.check_output([str(python),"-I","-c","import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"],
                timeout=20,text=True,creationflags=0x08000000).strip()
            raw=subprocess.check_output([tool,"-nostdin","-v","error","-i",str(path),
                "-vf","fps=12,scale=512:384:force_original_aspect_ratio=decrease,pad=512:384:(ow-iw)/2:(oh-ih)/2",
                "-frames:v","96","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],
                timeout=25,creationflags=0x08000000,stderr=subprocess.DEVNULL)
            if not raw: raise ValueError("Empty clip")
            decoded.put(raw)
        except (OSError,ValueError,subprocess.SubprocessError):
            decoded.put(None)
    def display():
        if decoded.empty():
            win.after(60,display)
            return
        raw=decoded.get()
        if not raw:
            screen.configure(text="Preview unavailable. Open the original file.")
            return
        state=[0,True]
        size=512*384*3
        def toggle():
            state[1]=not state[1]
            pause.configure(text="Pause" if state[1] else "Play")
        pause=button(bar,"Pause",toggle)
        pause.pack(side="left",padx=5)
        def show():
            if state[1]:
                pos=state[0]
                screen.photo=ImageTk.PhotoImage(Image.frombytes("RGB",(512,384),raw[pos:pos+size]))
                screen.configure(image=screen.photo,text="")
                state[0]=(pos+size)%len(raw)
            win.after(83,show)
        show()
    threading.Thread(target=load,daemon=True).start()
    display()

def workspace(root):
    """Keep navigation and job controls reachable on small or scaled desktops."""
    outer=tk.Frame(root,bg=BG)
    outer.pack(fill="both",expand=True)
    viewport=tk.Canvas(outer,bg=BG,highlightthickness=0)
    body=tk.Frame(viewport,bg=BG)
    item=viewport.create_window(0,0,anchor="nw",window=body)
    xbar=tk.Scrollbar(outer,orient="horizontal",command=viewport.xview)
    ybar=tk.Scrollbar(outer,command=viewport.yview)
    viewport.configure(xscrollcommand=xbar.set,yscrollcommand=ybar.set)
    outer.rowconfigure(0,weight=1)
    outer.columnconfigure(0,weight=1)
    viewport.grid(row=0,column=0,sticky="nsew")
    factor=max(1.,float(root.tk.call("tk","scaling"))/1.34)
    min_width,min_height=int(1040*factor),int(595*factor)
    def layout(e):
        w,h=max(e.width,min_width),max(e.height,min_height)
        viewport.itemconfigure(item,width=w,height=h)
        viewport.configure(scrollregion=(0,0,w,h))
        if w>e.width: xbar.grid(row=1,column=0,sticky="ew")
        else: xbar.grid_remove()
        if h>e.height: ybar.grid(row=0,column=1,sticky="ns")
        else: ybar.grid_remove()
    viewport.bind("<Configure>",layout)
    return body
