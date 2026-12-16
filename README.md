# Low VRAM AI

**Run bigger AI models on smaller GPUs.**

Windows research preview • CPU and CUDA chat • diffusion • vision • speech



## Start on Windows

1. Download the **Windows x64 portable ZIP** from [Releases](https://github.com/waybe123/Low-VRAM-AI/releases). Extract the entire folder and double-click Low-VRAM-AI.exe. This preview is unsigned.
2. Open **Setup** to choose an output folder. Select **Use CPU and speech** to start offline. Browse for a local GGUF or explicitly opt into the Qwen2.5 0.5B Q4_K_M starter download (491 MB, Apache 2.0). Model weights are separate.
3. For NVIDIA chat choose **Install CUDA** (about 770 MB). For diffusion, visual questions and transcription choose **Install media** (several GB, requires 14 GiB free). These install under %LOCALAPPDATA%/LowVRAMAI without a system Python installation. Check the session log for completion. Media models must be supplied separately.
4. Choose a workload and click **Queue job**. Chat uses automatic GPU selection by default. Choose cpu or cuda to force one backend. **Tune chat** benchmarks batches 128 and 512 and saves the faster wall-time result only when the answers match.

Settings stay in the Low VRAM AI folder under your home directory. The app never starts a network server automatically. Treat local executables and models as trusted inputs. Review model licenses. Process arguments can expose prompts to other local software.

![Windows application](desktop.png)

## CPU and CUDA on the same laptop

Qwen2.5 1.5B Instruct Q4_K_M, six CPU threads, 8192 context, identical prompt and answer. One run per setting, so these are observations rather than expected performance. [Raw measurements](comparison.json)

| Backend | Batch | Decode tokens/s | End to end | Sampled device use | Process tree RSS |
|---|---:|---:|---:|---:|---:|
| CPU | 128 | 29.20 | 3.469 s | 376 MiB | 1873 MiB |
| CUDA | 128 | 184.60 | 2.056 s | 1708 MiB | 1467 MiB |
| CPU | 512 | 29.45 | 3.437 s | 362 MiB | 1873 MiB |
| CUDA | 512 | 177.91 | 2.091 s | 1950 MiB | 1483 MiB |

Sampled peaks can miss spikes. Device use includes other applications. RSS can double-count shared pages. End-to-end time includes planning and startup. Decode speed excludes both. [Qwen2.5 3B](larger.json) also ran with all 37 layers on CUDA.

## What fits on a 6 GB laptop?

On one RTX 3060 Laptop GPU with 16 GB system memory, SD 1.5 generated the same PNG with two execution policies. Moving components between CPU and GPU and enabling VAE slicing and tiling reduced peak PyTorch tensor allocations by **658 MiB (22%)**. This measures allocated tensors, excluding CUDA context and allocator reserves. The two trials ran in order with different cache conditions. Do not infer a speedup.

| 384 × 384, seed 42, 12 steps | Peak allocated | Load to finish including setup inside run |
|---|---:|---:|
| [Resident](resident.json) | 2,990 MiB | 65.809 s |
| [Offload](offload.json) | 2,332 MiB | 13.058 s |

![Generated watercolor lighthouse](offload.png) ![Remix at sunset](remix.png)

[Raw CPU results](chat.json) · [Image ranking](rank.txt) · [Speech sample](sample.wav) · [Validation and limitations](PROGRESS.md)

## Local media models

The first installation downloads dependencies. Inference uses local model directories. Select the indicated files with Browse.

* Vision uses [SmolVLM 256M](https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct) with a local picture and question. [Example answer](vision.txt)
* Transcribe uses [Whisper Tiny English](https://huggingface.co/openai/whisper-tiny.en) with a 16-bit PCM WAV of up to 30 seconds. [Example output](asr.txt)
* Speech uses a Windows voice. No weights required.
* Animate uses the same SD 1.5 folder and adapter as Video, followed by a reference image. [Example clip](animate.mp4)

* Image and Remix take a local [SD 1.5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5) Diffusers directory with FP16 safetensors including the safety checker. Remix prompts for a source image, resized to a square.
* Rank uses [OpenCLIP ViT-B-32](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K) open_clip_model.safetensors and a local image. Enter comma-separated labels for cosine similarities.
* Video is experimental. Choose the SD folder and then the [ByteDance 2-step Diffusers adapter](https://huggingface.co/ByteDance/AnimateDiff-Lightning). See quality caveats before using.

## Build and reproduce

From a fresh checkout on Windows activate a Python 3.12 virtual environment, install requirements.txt and run build.ps1 in PowerShell. This downloads the hash-checked [llama.cpp build](https://github.com/ggml-org/llama.cpp/releases/tag/b13171). Run `python -m unittest -v` for CPU tests.

```powershell
python smoke.py $gguf
python benchmark.py $gguf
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

Set each variable to a local path. The optional API starts with `python api.py $gguf` after setting LVA_TOKEN to a long random secret. Send POST /chat to 127.0.0.1 port 8787 with Authorization bearer token and JSON body `{"prompt":"Hello"}`. Keep it local. Desktop and SDK media calls share an inference lock with chat and the API. Standalone media.py calls bypass that lock.

MIT for this project's code. Dependencies and models retain their own terms.

## Python wheel

Install the release wheel in Python 3.12 on Windows. The SDK uses the same per-user installed backends. For CPU chat set LVA_LLAMA_DIR to the extracted portable llama folder. Replace paths below with your own trusted local files.

```python
from low_vram_ai import hardware, plan, chat, measure, media
print(hardware())
print(plan("model.gguf"))
print(chat("model.gguf", "Explain evaporation."))
print(measure("model.gguf", "cuda", 128))
media("Image", "sd15", "ocean", "sea.png")
media("Video", "sd15", "ocean", "sea.mp4", source="motion.safetensors")
print(media("Vision", "SmolVLM", "What is visible?", "unused", source="sea.png"))
print(media("Transcribe", "whisper-tiny.en", "", "unused", source="sample.wav"))
```
