"""Experimental Windows Wan inference with local stable-diffusion.cpp and imageio-ffmpeg."""
from pathlib import Path
import sys,os,subprocess,tempfile,time,json,psutil
from runtime import hardware,reservation,launch
from installer import native_env,verify_native

def render(engine,folder,python,prompt,output,*,width=320,height=192,frames=17,fps=8,steps=16,seed=42,cancel=None,quality=False,guidance=5.0,stabilize=False):
    if not (1<=guidance<=10 and width%16==height%16==0 and 128<=width<=640 and 128<=height<=640 and
            5<=frames<=49 and frames%4==1 and 1<=fps<=30 and 1<=steps<=60):
        raise ValueError("Use multiples of 16 and 4n+1 frames")
    engine=Path(engine).absolute()
    if engine.name.lower()!="sd-cli.exe": raise ValueError("Expected sd-cli.exe")
    verify_native(engine.parent,"wan")
    python=Path(python).resolve()
    folder=Path(folder).resolve()
    output=Path(output).resolve()
    if output.exists(): raise FileExistsError(output)
    with reservation(),tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        if hardware()["available"]<4500: raise MemoryError("Close other jobs before running Wan")
        path=Path(tmp)
        (path/"prompt.txt").write_text(prompt,encoding="utf8")
        cmd=[engine,"-M","vid_gen","--diffusion-model",folder/"wan.gguf",
             "--t5xxl",folder/"umt5.gguf","--vae",folder/"vae.safetensors",
             "--prompt-file","prompt.txt","-W",str(width),"-H",str(height),
             "--video-frames",str(frames),"--fps",str(fps),"--steps",str(steps),
             "--cfg-scale",str(guidance),"--flow-shift","3","--sampling-method","euler",
             "-s",str(seed),"--mmap","--offload-to-cpu","--vae-tiling",
             "--backend","te=cpu","-t","6","-o","frame%03d.png"]
        if quality:
            cmd.remove("--vae-tiling")
            cmd.extend(["--negative-prompt","oversaturated, flicker, duplicate subject, distorted shapes, text, watermark, artifacts, blurry, low resolution"])
        start=time.monotonic()
        peak=ram=0
        with (path/"log").open("wb") as log,subprocess.Popen(cmd,cwd=tmp,env=native_env(),
                stdout=log,stderr=subprocess.STDOUT,creationflags=0x08000000) as child:
            process=psutil.Process(child.pid)
            try:
                while child.poll() is None:
                    if cancel and cancel.is_set(): raise InterruptedError("Wan cancelled")
                    if time.monotonic()-start>1200: raise TimeoutError("Wan timeout")
                    h=hardware()
                    if h["available"]<850: raise MemoryError("Low system RAM")
                    peak=max(peak,h["vram"]-h["free"])
                    try: ram=max(ram,process.memory_info().rss//1048576)
                    except psutil.Error: pass
                    time.sleep(.4)
            finally:
                if child.poll() is None: child.kill()
        if child.returncode or len(list(path.glob("frame*.png")))!=frames:
            raise RuntimeError((path/"log").read_text(errors="replace")[-1600:])
        if stabilize:
            encode=[python,"-I",Path(__file__).resolve().with_name("temporal.py"),str(fps)]
        else:
            ffmpeg=subprocess.check_output([python,"-I","-c","import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"],
                text=True,creationflags=0x08000000,timeout=30,env=native_env()).strip()
            encode=[ffmpeg,"-v","error","-framerate",str(fps),"-i","frame%03d.png",
                "-pix_fmt","yuv420p","-c:v","libx264","-crf","17","video.mp4"]
        result=launch(encode,cwd=tmp,timeout=180,cancel=cancel,creationflags=0x08000000,
                      env=native_env(),capture_output=True,text=True,errors="replace")
        if result.returncode: raise RuntimeError(result.stderr[-800:] or "Video encoding failed")
        (path/"video.mp4").rename(output)
        return dict(model="Wan2.1 T2V 1.3B Q4_K_M",width=width,height=height,frames=frames,
            fps=fps,steps=steps,seed=seed,quality=quality,stabilize=stabilize,guidance=guidance,seconds=round(time.monotonic()-start,3),rss_MiB=ram,device_MiB=peak)

if __name__=="__main__":
    print(json.dumps(render(*sys.argv[1:]),indent=2))
