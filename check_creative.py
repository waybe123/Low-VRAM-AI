"""Opt-in GPU test using the actual Tk queue. Pass a verified catalog storage root and empty output directory."""
from pathlib import Path
import sys, time, tkinter as tk
from unittest.mock import patch
from PIL import Image, ImageChops, ImageGrab

def main(storage,out):
    out.mkdir()
    with patch.object(Path,"home",return_value=out), patch.object(tk.Tk,"mainloop",lambda self:None):
        import desktop as app
        import library
    root=app.root
    def wait(predicate):
        end=time.monotonic()+300
        while time.monotonic()<end:
            root.update()
            log=app.log.get("1.0","end")
            if "Stopped" in log or "Setup stopped" in log: raise RuntimeError(log[-600:])
            if predicate(): return
            time.sleep(.08)
        raise TimeoutError(app.log.get("1.0","end")[-600:])
    def click(dialog,label):
        def children(parent):
            for child in parent.winfo_children():
                yield child
                yield from children(child)
        next(w for w in children(dialog) if isinstance(w,tk.Button) and w["text"].startswith(label)).invoke()
    try:
        wait(lambda:any(isinstance(x,tk.Toplevel) for x in root.winfo_children()))
        click(root,"Use CPU")
        source=Path(__file__).with_name("offload.png")
        app.models["output"]=str(out)
        app.models["Inpaint"]=str(storage/"weights"/"sd15")
        app.mode.set("Inpaint")
        app.scheduler.set("dpm")
        app.steps.set(20)
        app.refresh()
        app.prompt.delete("1.0","end")
        app.prompt.insert("1.0","watercolor of a white sailboat on the turquoise ocean, blue sky")
        def draw():
            editor=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel))
            canvas=next(x for x in editor.winfo_children() if isinstance(x,tk.Canvas))
            canvas.event_generate("<Button-1>",x=205,y=146)
            for y in range(146,246,12):
                for x in range(175,268,8):
                    canvas.event_generate("<B1-Motion>",x=x,y=y)
            editor.update()
            ImageGrab.grab(window=editor.winfo_id()).save(out/"editor.png")
            click(editor,"Apply mask")
        root.after(500,draw)
        original=app.studio.edit_mask
        def capture(*args):
            mask=original(*args)
            mask.save(out/"mask.png")
            return mask
        with patch.object(app.filedialog,"askopenfilename",return_value=str(source)),patch.object(app.studio,"edit_mask",capture):
            click(root,"Queue job")
        wait(lambda:len(app.latest)==1)
        result=Image.open(app.latest[-1]).convert("RGB")
        result.save(out/"paint.png")
        delta=ImageChops.difference(result,Image.open(source).convert("RGB"))
        delta=ImageChops.lighter(ImageChops.lighter(*delta.split()[:2]),delta.split()[2])
        mask=Image.open(out/"mask.png")
        assert not ImageChops.multiply(delta,ImageChops.invert(mask)).getbbox()
        assert delta.getbbox()
        print("Protected pixels unchanged. Changed pixels",sum(delta.histogram()[1:]),flush=True)
        app.events.put(library.acquire("lcm",storage,lambda _:None))
        wait(lambda:app.scheduler.get()=="lcm")
        app.prompt.delete("1.0","end")
        app.prompt.insert("1.0","a red lighthouse on the coast of Maine, golden sunset, watercolor painting, detailed")
        click(root,"Queue job")
        wait(lambda:len(app.latest)==2)
        (out/"adapter.png").write_bytes(app.latest[-1].read_bytes())
        print(app.log.get("1.0","end"))
    finally: root.destroy()

if __name__=="__main__": main(*[Path(p).resolve() for p in sys.argv[1:]])
