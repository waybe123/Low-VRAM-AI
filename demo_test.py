"""Capture the local application only. No system desktop or user settings are recorded."""
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import sys,time,shutil
from PIL import ImageGrab
from installer import STARTER

def record(model,output):
    with TemporaryDirectory() as tmp,patch.object(Path,"home",return_value=Path(tmp)),patch.object(tk.Tk,"mainloop",lambda self:None):
        home=Path(tmp)/"Low VRAM AI"
        home.mkdir()
        (home/"models.json").write_text("{}")
        import desktop as app
        root=app.root
        def capture(name):
            root.update()
            time.sleep(.25)
            root.update()
            ImageGrab.grab(window=root.winfo_id()).save(output/(name+".png"))
        def wait_for(text):
            end=time.monotonic()+180
            while time.monotonic()<end:
                root.update()
                log=app.log.get("1.0","end")
                if "Stopped" in log: raise RuntimeError(log[-600:])
                if text in log: return
                time.sleep(.05)
            raise TimeoutError(text)
        capture("launch")
        app.models["Chat"]=str(model)
        app.save()
        app.refresh()
        app.prompt.delete("1.0","end")
        app.prompt.insert("1.0","What is 12 times 8? Answer in one sentence.")
        capture("selected")
        app.enqueue(True)
        wait_for("Profile saved")
        capture("tuned")
        app.enqueue()
        wait_for("tokens/s")
        capture("chat")
        root.destroy()

if __name__=="__main__": record(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
