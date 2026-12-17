"""Exercise the real Tk starter download in a separate test home."""
import sys,time,tkinter as tk,json
from pathlib import Path
from unittest.mock import patch

def run(folder):
    folder.mkdir(parents=True,exist_ok=True)
    with patch.object(Path,"home",return_value=folder),patch.object(tk.Tk,"mainloop",lambda root:None):
        import desktop as app
        root=app.root
        root.withdraw()
        try:
            app.welcome()
            dialog=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel))
            with patch.object(app.messagebox,"askyesno",return_value=True):
                next(x for x in dialog.winfo_children() if isinstance(x,tk.Button)
                     and "starter" in x.cget("text")).invoke()
            def wait(check):
                end=time.monotonic()+600
                while time.monotonic()<end:
                    root.update()
                    text=app.log.get("1.0","end")
                    if "failed" in text or "Stopped" in text: raise RuntimeError(text)
                    if check(text): return
                    time.sleep(.1)
                raise TimeoutError("Setup timeout")
            wait(lambda text:"Verified Qwen" in text)
            assert app.path.get()==json.loads(app.settings.read_text())["Chat"]
            app.prompt.delete("1.0","end")
            app.prompt.insert("1.0","What is two plus two?")
            for device in ("cpu","cuda"):
                app.device.set(device)
                app.enqueue()
                wait(lambda text:device.upper()+" •" in text)
            print(app.log.get("1.0","end"))
        finally: root.destroy()

if __name__=="__main__": run(Path(sys.argv[1]).resolve())
