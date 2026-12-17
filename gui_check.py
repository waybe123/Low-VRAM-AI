"""Test-only frozen Tk entry point. Never imported by the distributed desktop."""
import json, os, sys, time, tkinter as tk
from pathlib import Path
from unittest.mock import patch

def main():
    # Require a new, dedicated working directory. No host settings are read.
    profile=Path.cwd()/"İlk kullanıcı"
    profile.mkdir()
    os.environ.update(USERPROFILE=str(profile),LOCALAPPDATA=str(profile),APPDATA=str(profile))
    with patch.object(tk.Tk,"mainloop",lambda root:None):
        import desktop as app
    root=app.root
    import library
    if app.home.parent!=profile or app.settings.exists():
        raise RuntimeError("Unexpected test profile")
    def widgets(parent):
        for child in parent.winfo_children():
            yield child
            yield from widgets(child)
    def press(parent,label):
        next(w for w in widgets(parent) if isinstance(w,tk.Button) and
             w.cget("text").startswith(label)).invoke()
    def wait(predicate):
        end=time.monotonic()+1200
        while time.monotonic()<end:
            root.update()
            log=app.log.get("1.0","end")
            if any(x in log for x in ("Stopped","failed","Library •","Setup stopped")):
                raise RuntimeError(log[-500:])
            if predicate(log): return
            time.sleep(.08)
        raise TimeoutError(log[-500:])
    results={}
    def record(key,result):
        results[key]=result
        Path("gui.json").write_text(json.dumps(results,indent=2))
        print(key,result,flush=True)
    def confirm(title,*args,**kwargs):
        if title not in ("Install model","Download starter model"):
            raise ValueError(title)
        return True
    try:
        with patch.object(app.messagebox,"askyesno",confirm):
            wait(lambda _:any(isinstance(w,tk.Toplevel) for w in root.winfo_children()))
            if "starter" in sys.argv:
                press(root,"Get starter")
                wait(lambda s:"Verified Qwen" in s)
                app.prompt.delete("1.0","end")
                app.prompt.insert("1.0","What is two plus two?")
                app.device.set("cpu")
                press(root,"Queue job")
                wait(lambda s:"tokens/s" in s and "CPU •" in s)
                answer=app.log.get("1.0","end").split("two plus two?")[-1].split("CPU •")[0].strip()
                if "four" not in answer.lower() and "4" not in answer: raise ValueError(answer)
                record("starter",answer)
            else:
                press(root,"Use CPU")
            for key in sys.argv[1:]:
                if key=="starter": continue
                app.log.delete("1.0","end")
                press(root,"Model library")
                title=library.NAMES[key]
                row=next(w.master for w in widgets(root) if isinstance(w,tk.Label)
                         and w.cget("text").startswith(title))
                press(row,"Install")
                wait(lambda s:"Model verified and selected" in s)
                saved=json.loads(app.settings.read_text())
                if saved[app.mode.get()]!=app.path.get() or not Path(app.path.get()).exists():
                    raise ValueError("Selection not persisted")
                record(key,dict(task=app.mode.get(),bytes=library.specs(key)["size"]))
    finally:
        root.destroy()

if __name__=="__main__": main()
