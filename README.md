# Low VRAM AI

**Run bigger AI models on smaller GPUs.** A Windows desktop runtime for local GGUF chat, SD 1.5 image generation, experimental video, visual questions and speech.

On a 6 GiB RTX 3060 Laptop GPU, sequential CPU offload reduced peak SD 1.5 tensor allocations from **2,990 to 935 MiB**. The same seeded PNG took 20.28 seconds instead of 12.94. [See all twelve runs](images.json).

[Download the last published Windows preview](https://github.com/waybe123/Low-VRAM-AI/releases/download/v0.2.0-preview/Low-VRAM-AI-Windows-x64-Portable.zip) · [Release history](https://github.com/waybe123/Low-VRAM-AI/releases) · [Acceptance checklist](ACCEPTANCE.md)

> The link points to 0.2.0, an unsigned earlier preview. The current source adds a model library, a runtime repair, Wan experiments and dependency updates. These changes have not been promoted to stable. For older builds, review [troubleshooting](TROUBLESHOOTING.md) before using media features.

## Start on Windows

1. Extract the **entire ZIP** and open **Low-VRAM-AI.exe**. Choose an output folder in Setup. Leave Windows protections enabled.
2. Choose **Get starter chat model** to download Qwen2.5 0.5B (491 MB) or browse to a trusted GGUF. The CPU path needs no CUDA toolkit. In the current source, starter setup also offers missing Visual C++ support files (2.1 MB) in the same confirmation. Setup installs them only for the application.
3. Enter a prompt and click **Queue job**. In current source, selecting **cuda** prompts for missing chat support. A media job also offers installation and then continues automatically. For optional image, video, vision and transcription jobs, use **Install media** and allow 14 GiB free space plus weights. The compatible driver is a separate prerequisite.

![Windows desktop application](desktop.png)

[Short demo with real app captures and video output](demo.gif) · [Setup and security](SECURITY.md) · [Hardware notes](HARDWARE.md)

Qwen2 desktop chat keeps up to eight prior turns per model in memory, dropping older pairs to fit. **New chat** clears the conversation for subsequent jobs. Other architectures use single-turn requests.

## Edit images and preview video

In **Inpaint**, describe the replacement, queue the job and paint the area to change. **Image settings** lets you load one SD 1.5 LoRA, adjust its weight and select a scheduler. The catalog includes LCM LoRA and two Lightning motion adapters. Use **Preview** for local playback. [Examples, measurements and limits](CREATIVE.md).

| Source | Selection | Result |
|---|---|---|
| ![Source](offload.png) | ![Brush mask](samples/editor.png) | ![Sailboat](samples/paint.png) |

[33-frame Wan sailboat](samples/sailing33.mp4) · [Filtered beach](samples/coast.mp4) · [Four-step waterfall](samples/falls.mp4) · [Wan Soft](samples/cat-soft.mp4) · [Wan Detail](samples/cat-hq.mp4)

**Flicker → Reduce** applies motion-compensated smoothing during export. On 11 saved clips the median relative reduction in motion-aligned brightness error was 14.95%. Some fine detail and motion can be lost. Filtering is optional. [Method, limitations and examples](MOTION.md).

## What ran on the test laptop?

| Task | Tested model | Evidence and limits |
|---|---|---|
| Chat | Qwen2.5 Instruct 0.5B, 1.5B, 3B, 7B | [Starter](starter.log), [repeated comparison](cached.json), [3B](larger.json), [7B hybrid](seven.json). The 7B Q4_K_S test used 24 GPU layers and a 2,048-token allocation. |
| Images | SD 1.5 FP16 | [Watercolor](offload.png), [image remix](remix.png), [portrait](portrait.png) |
| Text to video | AnimateDiff-Lightning 2-step with SD 1.5 | [512 × 512 at 4 fps](sail.mp4) and [512 × 320 at 8 fps](wide.mp4), 16 frames each |
| Image conditioning | AnimateDiff video-to-video | [Lighthouse](animate.mp4) and [boat](boats.mp4). Source repeated as input to diffusion. Subtle motion, no identity guarantee. |
| Experimental video | Wan 2.1 T2V 1.3B Q4_K_M | [448 × 256 cat](cat.mp4) has severe color distortion. [320 × 192 attempt](wan.mp4) failed the visual quality check despite decoding correctly. |
| Vision | SmolVLM 256M Instruct and OpenCLIP ViT-B-32 | [Short answer](integration.log) and [image ranking](rank.txt) |
| Audio | Whisper Tiny English and Windows speech | [WAV](sample.wav) and [ASR](asr.txt). Longer test had word errors. SRT uses approximate chunk timing. |

Model library downloads are opt-in. Files are checked against [the manifest](catalog.json). Cached files, the Qwen download and an interrupted [Whisper tokenizer transfer](resume.log) were exercised. A [Windows workflow](https://github.com/waybe123/Low-VRAM-AI/actions/runs/50033210205) exercised the original six entries in a separate frozen test build, including the shared SD 1.5 dependency. The harness supplies confirmation. Clean interactive desktop installation remains open. No model weights are bundled. Review [third-party terms](THIRD_PARTY_NOTICES.md).

## How much memory does offloading save?

![Memory and latency comparison](allocation.svg)

| SD 1.5 policy | Peak tensor allocation | Sampled host RSS | End-to-end median |
|---|---:|---:|---:|
| Resident | 2,990 MiB | 2,134 MiB | 12.94 s |
| Model offload | 2,332 MiB | 4,123 MiB | 14.11 s |
| Sequential | 935 MiB | 3,470 MiB | 20.28 s |

One warm-up and three measured runs per policy. All twelve PNG hashes matched in that environment. Library upgrades changed the PNG, so comparisons are only valid within a dependency set. [CSV](images.csv) · [Raw JSON](images.json) · [Methodology](BENCHMARKS.md).

With a **1,800 MiB PyTorch allocator cap**, normal offload failed at 1,740 MiB allocated. The worker exited, a new process used sequential offload under the same cap and produced the same PNG as the uncapped run on the updated stack. [Recovery data](retested.json). The operating system and other processes retained GPU memory.

## Is chat faster than llama.cpp?

The same llama.cpp build does the inference. With matching batch and context, median end-to-end times were **1.850 s directly** and **1.858 s through automatic planning**. A 14-layer hybrid configuration cut sampled whole-device use by 532 MiB while latency increased to 2.612 s. [Raw JSON](cached.json) · [CSV](cached.csv). No speed advantage over the engine is established.

## How the runtime works

```mermaid
flowchart LR
  A[Desktop / SDK / loopback chat API] --> B[GGUF planner or media settings]
  B --> C[Windows job lock]
  C --> D[llama.cpp CPU or CUDA]
  C --> E[Python media process]
  C --> F[Wan Vulkan process]
  E -->|CUDA allocation error only| G[One sequential retry]
  E --> H[Local SQLite measurements]
```

The planner reads GGUF metadata, estimates grouped-query KV allocation, reserves workspace, and limits GPU layers using free memory. Chat tuning compares two real batch sizes and saves a profile only when both outputs agree. Media estimates include a safety margin. [Calibration](calibration.json) did not improve average error on unseen image shapes, so reuse is now restricted to matching settings.

![Generated watercolor](offload.png) ![Remix](remix.png)

## Reproduce the results

Use a Windows Python 3.12 virtual environment with requirements.txt, then run build.ps1 on a fresh checkout. The build downloads a hash-checked CPU backend. See [developer notes](DEVELOPING.md), [contribution guide](CONTRIBUTING.md), [test report](TESTS.md) and [known gaps](ACCEPTANCE.md).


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
media("Inpaint", "sd15", "a sailboat", "edit.png", source="offload.png", mask="samples/mask.png", scheduler="dpm", steps=20)
media("Image", "sd15", "ocean", "fast.png", lora="pytorch_lora_weights.safetensors", scheduler="lcm")
media("Video", "sd15", "ocean", "sea.mp4", source="motion.safetensors")
print(media("Vision", "SmolVLM", "What is visible?", "unused", source="sea.png"))
print(media("Transcribe", "whisper-tiny.en", "", "unused", source="sample.wav"))
```
