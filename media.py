"""Local-only CUDA worker. One process per job releases all CUDA allocations."""
import argparse, json, time, os, sys
sys.stdout.reconfigure(encoding="utf-8")
os.environ["HF_HUB_OFFLINE"] = "1"
import torch
from PIL import Image

def run(a):
    epoch = time.perf_counter()
    stages = {}
    def mark(stage):
        print("STAGE "+stage,flush=True)
        torch.cuda.synchronize()
        stages[stage] = [round(time.perf_counter()-epoch,3),
                         round(torch.cuda.max_memory_allocated()/2**20)]
        torch.cuda.reset_peak_memory_stats()
    if a.limit_mib:
        total=torch.cuda.get_device_properties(0).total_memory
        torch.cuda.set_per_process_memory_fraction(a.limit_mib*2**20/total,device=0)
    mark("init")
    if a.mode == "Transcribe":
        import subprocess,numpy as np,imageio_ffmpeg
        from pathlib import Path
        from transformers import WhisperProcessor, WhisperForConditionalGeneration
        source=Path(a.input).resolve(strict=True)
        if source.suffix.lower() not in (".wav",".mp3",".flac",".ogg",".m4a"): raise ValueError("Unsupported audio format")
        raw=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-loglevel","error",
            "-protocol_whitelist","file","-i",str(source),"-vn","-t","1801","-ac","1","-ar","16000",
            "-f","s16le","-"],timeout=180,creationflags=0x08000000)
        samples=np.frombuffer(raw,dtype="<i2")
        if not 0<len(samples)<=1800*16000: raise ValueError("Choose audio up to 30 minutes")
        def timestamp(n):
            ms=n//16
            return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
        processor=WhisperProcessor.from_pretrained(a.model,local_files_only=True)
        model=WhisperForConditionalGeneration.from_pretrained(a.model,local_files_only=True,
            use_safetensors=True,dtype=torch.float16).cuda().eval()
        captions=[]
        for i,start in enumerate(range(0,len(samples),25*16000),1):
            chunk=samples[start:start+25*16000].astype("float32")/32768
            data=processor(chunk,sampling_rate=16000,return_tensors="pt",return_attention_mask=True)
            ids=model.generate(data.input_features.half().cuda(),attention_mask=data.attention_mask.cuda(),max_new_tokens=256)
            words=processor.batch_decode(ids,skip_special_tokens=True)[0].strip()
            print("STAGE audio chunk "+str(i),flush=True)
            print(words)
            captions.append(f"{i}\n{timestamp(start)} --> {timestamp(start+len(chunk))}\n{words}\n")
        if a.output!="unused":
            Path(a.output).with_suffix(".srt").write_text("\n".join(captions),encoding="utf8")
    elif a.mode=="Vision":
        from transformers import AutoProcessor,AutoModelForImageTextToText
        processor=AutoProcessor.from_pretrained(a.model,local_files_only=True)
        model=AutoModelForImageTextToText.from_pretrained(a.model,local_files_only=True,
            use_safetensors=True,dtype=torch.float16).cuda().eval()
        msg=[dict(role="user",content=[dict(type="image"),dict(type="text",text=a.prompt)])]
        text=processor.apply_chat_template(msg,add_generation_prompt=True,tokenize=False)
        data=processor(text=text,images=[Image.open(a.input).convert("RGB")],return_tensors="pt")
        data=data.to("cuda",dtype=torch.float16)
        ids=model.generate(**data,max_new_tokens=80,do_sample=False)
        print(processor.batch_decode(ids[:,data.input_ids.shape[1]:],skip_special_tokens=True)[0])
    elif a.mode == "Rank":
        from pathlib import Path
        from safetensors.torch import load_file
        weights=Path(a.model)
        if weights.suffix.lower()!=".safetensors" or not weights.is_file():
            raise ValueError("Choose local OpenCLIP ViT-B-32 .safetensors weights")
        import open_clip
        model, _, preprocess = open_clip.create_model_and_transforms(
            "ViT-B-32", pretrained=None, device="cuda")
        model.load_state_dict(load_file(str(weights)),strict=True)
        print("STAGE verified OpenCLIP tensor keys",flush=True)
        labels = a.prompt.split(",")
        with torch.inference_mode():
            x = model.eval().encode_image(preprocess(Image.open(a.input)).unsqueeze(0).cuda(),normalize=True)
            y = model.encode_text(open_clip.tokenize(labels).cuda(),normalize=True)
            print(dict(zip(labels,(x@y.T)[0].tolist())))
    else:
        from diffusers import StableDiffusionPipeline, StableDiffusionImg2ImgPipeline
        cls = StableDiffusionPipeline
        kwargs, opts = {}, dict(height=a.height or a.size,width=a.width or a.size)
        if a.mode=="Inpaint":
            from diffusers import StableDiffusionInpaintPipeline
            from PIL import ImageOps
            cls=StableDiffusionInpaintPipeline
            original=ImageOps.exif_transpose(Image.open(a.input)).convert("RGB")
            mask=ImageOps.exif_transpose(Image.open(a.mask)).convert("L").point(lambda v:255 if v>=128 else 0)
            if mask.size!=original.size or not mask.getbbox():
                raise ValueError("Use a matching mask with a white area to repaint")
            opts.update(image=original,mask_image=mask,strength=1.)
        if a.mode == "Remix":
            cls = StableDiffusionImg2ImgPipeline
            opts = dict(image=Image.open(a.input).convert("RGB").resize((a.width or a.size,a.height or a.size)))
        if a.mode in ("Video","Animate"):
            from diffusers import AnimateDiffPipeline, MotionAdapter, EulerDiscreteScheduler
            from safetensors.torch import load_file
            from accelerate import init_empty_weights
            from diffusers import UNet2DConditionModel,UNetMotionModel
            # Assemble one motion network from the original tensor storage. Constructing
            # an initialized FP32 motion UNet here would temporarily double the weights.
            base=UNet2DConditionModel.from_pretrained(a.model,subfolder="unet",local_files_only=True,
                variant="fp16",use_safetensors=True,torch_dtype=torch.float16)
            with init_empty_weights(include_buffers=False):
                adapter=MotionAdapter()
            adapter.load_state_dict(load_file(a.input),strict=True,assign=True)
            adapter.half()
            with init_empty_weights(include_buffers=False):
                motion=UNetMotionModel.from_unet2d(base,adapter,load_weights=False)
            state=base.state_dict()
            extra=adapter.state_dict()
            if state.keys() & extra.keys(): raise ValueError("Overlapping motion weights")
            state.update(extra)
            motion.load_state_dict(state,strict=True,assign=True)
            motion.eval().half()
            cls = AnimateDiffPipeline
            kwargs.update(unet=motion,motion_adapter=None)
            del state,extra,base,adapter
            opts.update(num_frames=a.frames,guidance_scale=1.)
            if a.mode=="Animate":
                from diffusers import AnimateDiffVideoToVideoPipeline
                cls=AnimateDiffVideoToVideoPipeline
                if a.preserve:
                    class ReferencePipeline(AnimateDiffVideoToVideoPipeline):
                        def encode_video(self,video,generator,decode_chunk_size=16):
                            # The input is one repeated still. Share the posterior mode,
                            # leaving independent scheduler noise to drive the motion.
                            z=self.vae.encode(video[:1]).latent_dist.mode()
                            return z.expand(len(video),-1,-1,-1)
                    cls=ReferencePipeline
                opts.pop("num_frames")
                opts.update(video=[Image.open(a.reference).convert("RGB")]*a.frames,strength=.16 if a.preserve else .8,
                            enforce_inference_steps=a.preserve)
        pipe = cls.from_pretrained(a.model, local_files_only=True, use_safetensors=True,
            variant="fp16",torch_dtype=torch.float16,**kwargs)
        if a.mode in ("Video","Animate"):
            pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config,
                timestep_spacing="trailing",beta_schedule="linear")
        elif a.scheduler!="default":
            from diffusers import LCMScheduler, DDIMScheduler, DPMSolverMultistepScheduler
            scheduler={"lcm":LCMScheduler,"ddim":DDIMScheduler,"dpm":DPMSolverMultistepScheduler}[a.scheduler]
            pipe.scheduler=scheduler.from_config(pipe.scheduler.config)
            if a.scheduler=="lcm":
                if not a.lora: raise ValueError("Select an LCM adapter first")
                opts["guidance_scale"]=1.
        if a.lora:
            import pathlib
            lora=pathlib.Path(a.lora).resolve(strict=True)
            if a.mode not in ("Image","Inpaint","Remix") or lora.suffix.lower()!=".safetensors" or not 0<=a.scale<=1.5:
                raise ValueError("Use SD 1.5 LoRA safetensors at scale 0 to 1.5")
            if a.scale:
                pipe.load_lora_weights(str(lora.parent),weight_name=lora.name,adapter_name="local",
                                       local_files_only=True,use_safetensors=True)
                pipe.set_adapters(["local"],adapter_weights=[a.scale])
        if a.policy == "resident":
            if a.mode in ("Video","Animate"):
                pipe.vae.enable_slicing()
                pipe.vae.enable_tiling()
            pipe.to("cuda")
        else:
            pipe.vae.enable_slicing()
            pipe.vae.enable_tiling()
            if a.policy=="sequential": pipe.enable_sequential_cpu_offload()
            else: pipe.enable_model_cpu_offload()
        mark("loaded")
        def step(p,i,t,k):
            print(f"STAGE step {i+1}/{p.num_timesteps}",flush=True)
            if i == p.num_timesteps-1: mark("denoised")
            return k
        result = pipe(prompt=a.prompt, generator=torch.Generator().manual_seed(a.seed),
                      num_inference_steps=a.steps, callback_on_step_end=step, **opts)
        if a.mode in ("Video","Animate"):
            if a.stabilize:
                import runpy
                from pathlib import Path
                print("STAGE motion filter",flush=True)
                encode=runpy.run_path(str(Path(__file__).with_name("temporal.py")))["encode"]
                encode(result.frames[0],a.output,a.fps)
            else:
                from diffusers.utils import export_to_video
                export_to_video(result.frames[0],a.output,fps=a.fps,quality=9)
        else:
            output=result.images[0]
            if a.mode=="Inpaint":
                if any(result.nsfw_content_detected or []):
                    raise ValueError("Image blocked by safety checker")
                from PIL import ImageFilter,ImageChops
                inner=mask.filter(ImageFilter.GaussianBlur(4)).point(lambda x:max(0,2*x-255))
                # Keep thin brush strokes while limiting feathering to the selected pixels.
                alpha=ImageChops.multiply(mask,ImageChops.lighter(inner,mask.point(lambda x:x//4)))
                output=Image.composite(output.resize(original.size,Image.Resampling.LANCZOS),original,alpha)
            output.save(a.output)
    mark("finished")
    print(json.dumps(dict(mode=a.mode,policy=a.policy,size=a.size,steps=a.steps,
                          preserve=a.preserve,stabilize=a.stabilize,scheduler=a.scheduler,lora_scale=a.scale if a.lora else None,
                          width=a.width or a.size,height=a.height or a.size,seed=a.seed,
                          frames=a.frames if a.mode in ("Video","Animate") else 1,
                          phase_elapsed_s_peak_allocated_MiB=stages)))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for field in ["mode","model","prompt","output"]: p.add_argument(field)
    p.add_argument("--limit-mib",type=int,help="PyTorch allocator ceiling for reproducible pressure tests")
    p.add_argument("--input")
    p.add_argument("--preserve",action="store_true")
    p.add_argument("--reference")
    p.add_argument("--mask")
    p.add_argument("--lora")
    p.add_argument("--scale",type=float,default=1.)
    p.add_argument("--scheduler",choices=["default","ddim","dpm","lcm"],default="default")
    p.add_argument("--policy",default="offload",choices=["resident","offload","sequential"])
    p.add_argument("--size",type=int,default=None)
    p.add_argument("--steps",type=int,default=12)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--frames",type=int,choices=(8,16),default=16)
    p.add_argument("--stabilize",action="store_true")
    p.add_argument("--fps",type=int,choices=range(1,31),default=4)
    p.add_argument("--height",type=int,choices=range(256,769,64))
    p.add_argument("--width",type=int,choices=range(256,769,64))
    args=p.parse_args()
    if args.mode=="Inpaint" and (not args.input or not args.mask): p.error("Inpaint requires --input and --mask")
    if args.preserve and args.mode!="Animate": p.error("Preserve requires Animate")
    if not 1<=args.steps<=80: p.error("Choose 1 to 80 steps")
    if args.mode in ("Video","Animate") and (args.lora or args.scheduler!="default"):
        p.error("Video uses a dedicated motion adapter and scheduler")
    if args.prompt=="@local-prompt": args.prompt=os.environ.pop("LVA_MEDIA_PROMPT")
    if args.size is None: args.size=512 if args.mode in ('Video','Animate') else 384
    try:
        run(args)
    except torch.cuda.OutOfMemoryError as error:
        import sys
        print(json.dumps(dict(error="cuda_oom",policy=args.policy,limit_mib=args.limit_mib,
            allocated_mib=round(torch.cuda.memory_allocated()/2**20),
            peak_mib=round(torch.cuda.max_memory_allocated()/2**20),
            message=str(error)[:400])),file=sys.stderr)
        sys.exit(42)
