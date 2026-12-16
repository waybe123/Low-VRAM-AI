"""Local integration checks. Supply a trusted Qwen GGUF on the command line."""
import http.client,json,os,sys,threading,time,tkinter as tk
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from api import Handler,HTTPServer

def exercise(root):
    import desktop
    # Exercise the actual queue and widgets against local inference.
    root.after(400,root.quit)
    root.update()
    time.sleep(.45)
    root.update()
    welcome=next(child for child in root.winfo_children() if isinstance(child,tk.Toplevel))
    next(w for w in welcome.winfo_children() if isinstance(w,tk.Button) and "CPU" in w.cget("text")).invoke()
    desktop.path.set(str(model))
    desktop.enqueue()
    desktop.mode.set("Speech")
    desktop.refresh()
    desktop.enqueue()
    end=time.monotonic()+90
    while time.monotonic()<end:
        root.update()
        text=desktop.log.get("1.0","end")
        if "Stopped" in text: raise RuntimeError(text)
        if "tokens/s" in text and ".wav" in text:
            print("Tk queue passed")
            break
        time.sleep(.05)
    else: raise TimeoutError("Tk jobs timed out")
    root.destroy()

if __name__=="__main__":
    model=Path(sys.argv[1]).resolve(strict=True)
    with TemporaryDirectory() as tmp,patch.object(Path,"home",return_value=Path(tmp)),patch.object(tk.Tk,"mainloop",lambda root:None):
        import desktop
        exercise(desktop.root)
    with HTTPServer(("127.0.0.1",0),Handler) as server:
        server.model=model
        server.auth=b"Bearer local-test"
        thread=threading.Thread(target=server.handle_request)
        thread.start()
        client=http.client.HTTPConnection(*server.server_address,timeout=60)
        client.request("POST","/chat",json.dumps({"prompt":"What is two plus two?"}),
                       {"Authorization":"Bearer local-test"})
        response=client.getresponse()
        assert response.status==200 and json.loads(response.read())["text"]
        client.close()
        thread.join()
        print("Authenticated API inference passed")
