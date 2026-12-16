# Low VRAM AI

**Run bigger AI models on smaller GPUs.**

Windows research preview • CPU GGUF chat • optional NVIDIA diffusion worker • local speech

![Windows app](desktop.png)

## What fits on a 6 GB laptop?

On one RTX 3060 Laptop GPU with 16 GB system memory, SD 1.5 generated the same PNG with two execution policies. Moving components between CPU and GPU and enabling VAE slicing and tiling reduced peak PyTorch tensor allocations by **658 MiB (22%)**. This measures allocated tensors, excluding CUDA context and allocator reserves. The two trials ran in order with different cache conditions. Do not infer a speedup.

| 384 × 384, seed 42, 12 steps | Peak allocated | Load to finish including setup inside run |
|---|---:|---:|
| [Resident](resident.json) | 2,990 MiB | 65.809 s |
| [Offload](offload.json) | 2,332 MiB | 13.058 s |

![Generated watercolor lighthouse](offload.png) ![Remix at sunset](remix.png)

[Raw CPU results](chat.json) · [Image ranking](rank.txt) · [Speech sample](sample.wav) · [Validation and limitations](PROGRESS.md)

## Try the Windows preview

Extract the entire portable ZIP from [Releases](https://github.com/waybe123/Low-VRAM-AI/releases). Double-click Low-VRAM-AI.exe. The unsigned preview includes llama.cpp CPU and uses your Windows voice. No weights are bundled. For an immediate test choose Speech, type a sentence and queue it. Open outputs to hear the WAV.

For Chat choose Browse and select a trusted local Qwen2.5 1.5B Instruct Q4_K_M GGUF. Queue a prompt. Each request starts fresh and allows up to 128 generated tokens. Model selections persist in the Low VRAM AI folder under your home directory. Review each model's license before use. No automatic downloads or public listener. Prompts may be visible in process arguments. Treat model files, local configurations and the Python executable as trusted inputs. Do not run as administrator.

## Optional media setup for developers

Use a separate Python 3.12 environment. Install torch 2.8.0 and torchvision 0.23.0 from the PyTorch cu126 wheel index, then run `python -m pip install -r media-lock.txt`. Use Media Python to select that environment's python.exe. Requires CUDA. Allow several GB for dependencies.

* Image and Remix take a local [SD 1.5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5) Diffusers directory with FP16 safetensors including the safety checker. Remix prompts for a source image, resized to a square.
* Rank uses [OpenCLIP ViT-B-32](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K) open_clip_model.safetensors and a local image. Enter comma-separated labels for cosine similarities.
* Video is experimental. Choose the SD folder and then the [ByteDance 2-step Diffusers adapter](https://huggingface.co/ByteDance/AnimateDiff-Lightning). See quality caveats before using.

## Build and reproduce

From a fresh checkout on Windows activate a Python 3.12 virtual environment, install requirements.txt and run build.ps1 in PowerShell. This downloads the hash-checked [llama.cpp build](https://github.com/ggml-org/llama.cpp/releases/tag/b13171). Run `python -m unittest -v` for CPU tests.

```powershell
python runtime.py $gguf "Describe the water cycle in three short sentences."
python -c "from runtime import chat; import sys; print(chat(sys.argv[1], 'Hello'))" $gguf
# In the media environment
foreach ($policy in 'resident','offload') {
  python media.py Image $sd 'a small red lighthouse on a rocky island, blue ocean, watercolor illustration' "$policy.png" --policy $policy
}
python media.py Remix $sd 'a lighthouse at sunset, watercolor' remix.png --input offload.png
python media.py Rank $clip 'lighthouse,train,cat' unused --input offload.png
python media.py Video $sd 'a sailboat moving across blue water, ocean waves' sail.mp4 --input $adapter --steps 2
```

Set each variable to a local path. The optional API starts with `python api.py $gguf` after setting LVA_TOKEN to a long random secret. Send POST /chat to 127.0.0.1 port 8787 with Authorization bearer token and JSON body `{"prompt":"Hello"}`. Keep it local. Separate clients and desktop instances have independent queues.

MIT for this project's code. Dependencies and models retain their own terms.
