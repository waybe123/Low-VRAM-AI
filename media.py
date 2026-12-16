"""Local-only CUDA worker. One process per job releases all CUDA allocations."""
import argparse, json, time, os
os.environ["HF_HUB_OFFLINE"] = "1"
import torch
from PIL import Image

def run(a):
    start = time.perf_counter()
    stages = {}
    def mark(stage):
        torch.cuda.synchronize()
        stages[stage] = [round(time.perf_counter()-start,3),
                         round(torch.cuda.max_memory_allocated()/2**20)]
        torch.cuda.reset_peak_memory_stats()
    mark("init")
    if a.mode == "Rank":
        import open_clip
        model, _, preprocess = open_clip.create_model_and_transforms(
            "ViT-B-32", pretrained=a.model, device="cuda")
        labels = a.prompt.split(",")
        with torch.inference_mode():
            x = model.eval().encode_image(preprocess(Image.open(a.input)).unsqueeze(0).cuda(),normalize=True)
            y = model.encode_text(open_clip.tokenize(labels).cuda(),normalize=True)
            print(dict(zip(labels,(x@y.T)[0].tolist())))
    else:
        from diffusers import StableDiffusionPipeline, StableDiffusionImg2ImgPipeline
        cls = StableDiffusionPipeline
        kwargs, opts = {}, dict(height=a.size,width=a.size)
        if a.mode == "Remix":
            cls = StableDiffusionImg2ImgPipeline
            opts = dict(image=Image.open(a.input).convert("RGB").resize((a.size,a.size)))
        if a.mode == "Video":
            from diffusers import AnimateDiffPipeline, MotionAdapter, EulerDiscreteScheduler
            from safetensors.torch import load_file
            adapter = MotionAdapter().half()
            adapter.load_state_dict(load_file(a.input))
            cls = AnimateDiffPipeline
            kwargs["motion_adapter"] = adapter
            opts.update(num_frames=16,guidance_scale=1.)
        pipe = cls.from_pretrained(a.model, local_files_only=True, use_safetensors=True,
            variant="fp16",torch_dtype=torch.float16,**kwargs)
        if a.mode == "Video":
            pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config,
                timestep_spacing="trailing",beta_schedule="linear")
        if a.policy == "resident":
            pipe.to("cuda")
        else:
            pipe.enable_vae_slicing()
            pipe.enable_vae_tiling()
            pipe.enable_model_cpu_offload()
        mark("loaded")
        def step(p,i,t,k):
            if i == a.steps-1: mark("denoised")
            return k
        result = pipe(a.prompt, generator=torch.Generator().manual_seed(42),
                      num_inference_steps=a.steps, callback_on_step_end=step, **opts)
        if a.mode == "Video":
            from diffusers.utils import export_to_video
            export_to_video(result.frames[0],a.output,fps=4)
        else:
            result.images[0].save(a.output)
    mark("finished")
    print(json.dumps(dict(mode=a.mode,policy=a.policy,size=a.size,steps=a.steps,
                          phase_elapsed_s_peak_allocated_MiB=stages)))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for field in ["mode","model","prompt","output"]: p.add_argument(field)
    p.add_argument("--input")
    p.add_argument("--policy",default="offload",choices=["resident","offload"])
    p.add_argument("--size",type=int,default=None)
    p.add_argument("--steps",type=int,default=12)
    args=p.parse_args()
    if args.size is None: args.size=512 if args.mode=='Video' else 384
    run(args)


