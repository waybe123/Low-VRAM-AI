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
                raise RuntimeError(log[-1200:])
            if predicate(log): return
            time.sleep(.08)
        raise TimeoutError(log[-500:])
    if "offline" in sys.argv:
        # The isolated guest receives verified inputs through a read-only mapping.
        import installer,shutil
        installer.install_runtime(Path("C:/Input/crt.whl"))
        shutil.copyfile("C:/Input/starter.gguf",app.home/installer.STARTER)
    results={}
    def record(key,result):
        results[key]=result
        Path("gui.json").write_text(json.dumps(results,indent=2))
        print(key,result,flush=True)
    def confirm(title,*args,**kwargs):
        if title not in ("Install model","Download starter model","Install Media","Install CUDA","Visual C++ support required"):
            raise ValueError(title)
        return True
    try:
        with patch.object(app.messagebox,"askyesno",confirm):
            wait(lambda _:any(isinstance(w,tk.Toplevel) for w in root.winfo_children()))
            if "starter" in sys.argv:
                import installer
                missing=installer.needs_runtime()
                press(root,"Get starter")
                wait(lambda s:"Verified Qwen" in s)
                if installer.needs_runtime(): raise RuntimeError("Starter did not prepare CPU support")
                record("runtime",dict(required=missing,private=installer.CRT.is_dir(),window=root.state()))
                app.prompt.delete("1.0","end")
                app.prompt.insert("1.0","What is two plus two?")
                app.device.set("cpu")
                press(root,"Queue job")
                wait(lambda s:"tokens/s" in s and "CPU •" in s)
                answer=app.log.get("1.0","end").split("two plus two?")[-1].split("CPU •")[0].strip()
                if "four" not in answer.lower() and "4" not in answer: raise ValueError(answer)
                record("starter",answer)
                press(root,"New chat")
                for question in ("Remember my code word is MARBLE. Reply OK.",
                                 "What is my code word? Reply with just the word."):
                    app.log.delete("1.0","end")
                    app.prompt.delete("1.0","end")
                    app.prompt.insert("1.0",question)
                    press(root,"Queue job")
                    wait(lambda s:"tokens/s" in s)
                if "MARBLE" not in app.log.get("1.0","end").upper():
                    raise ValueError("Missing context")
                press(root,"New chat")
                if app.session: raise ValueError("Reset failed")
                record("context","Recall and reset passed")
                print("Tk desktop",root.winfo_screenwidth(),root.winfo_screenheight(),root.state(),root.winfo_geometry(),flush=True)
                for task in app.examples:
                    app.navigate(task)
                    root.update()
                    root.update_idletasks()
                    if bool(app.image_btn.winfo_ismapped())!=(task in ("Image","Remix","Inpaint")):
                        raise AssertionError(f"Image controls: {task} root={root.winfo_ismapped()} main={app.main.winfo_geometry()} settings={app.image_btn.winfo_geometry()} row={app.advanced.winfo_geometry()}")
                app.navigate("Chat")
                record("tasks",len(app.examples))
            else:
                press(root,"Use CPU")
            for key in sys.argv[1:]:
                if key in ("starter","offline"): continue
                if key in ("cuda-job","media-job"):
                    app.log.delete("1.0","end")
                    chat=key=="cuda-job"
                    app.mode.set("Chat" if chat else "Transcribe")
                    app.refresh()
                    app.path.set(str(Path("model.gguf" if chat else "whisper").resolve(strict=True)))
                    app.device.set("cuda")
                    app.prompt.delete("1.0","end")
                    app.prompt.insert("1.0","What is two plus two?")
                    with patch.object(app.filedialog,"askopenfilename",return_value=str(Path("sample.wav").resolve())):
                        press(root,"Queue job")
                    wait(lambda s:"CUDA •" in s if chat else "Finished •" in s)
                    log=app.log.get("1.0","end")
                    if ("four" if chat else "smaller") not in log.lower():
                        raise ValueError(log[-400:])
                    record(key,log[-400:])
                    continue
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
