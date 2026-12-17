# Validation record • developer preview

See [current results](BENCHMARKS.md), [test coverage](TESTS.md) and [remaining gates](ACCEPTANCE.md) for the December 17 update. The following notes describe earlier runs before the media dependency upgrade and Wan experiments.

## Earlier working paths

One Windows laptop, NVIDIA RTX 3060 Laptop 6144 MiB, 16088 MiB usable host RAM. Python 3.12.9, torch 2.8.0+cu126. Each JSON phase pair gives cumulative seconds after entering run and peak MiB allocated since the previous boundary. Imports, process startup and CUDA context costs are outside these numbers. The newer chat comparison additionally samples process-tree RSS and device use.

* CPU Qwen2.5 1.5B Instruct Q4_K_M, llama.cpp 13171, 6 threads. Two batch trials gave 31.91 and 27.55 decode tokens/s. Same output, two sentences despite requesting three. 8192 context allocated, capacity not stress-tested. A packaged verification run answered two plus two correctly.
* SD 1.5 FP16 snapshot 451f4fe16113bff5a5d2269ed5ad43b0592e9a14. Resident and offload output SHA-256 9f9d157306fc99c581813dc392ef322c5df7cee437f9b4b2e934856a390bbb3a. [Remix](remix.json) used 2500 MiB. OpenCLIP ranked lighthouse first of three. Speech used Windows System.Speech.
* In this first study only [AnimateDiff-Lightning 2-step](https://huggingface.co/ByteDance/AnimateDiff-Lightning) with SD 1.5 was tested for video. Adapter SHA-256 fbd62904484d3e0842aa6c2f12d919ef91bacac45d36b1a13ae1ba10b5da4fdd. An initial 384 square 8-frame run decoded but yielded severe artifacts. [512 square sample](sail.mp4) decoded to 16 RGB frames at 4 fps. [27.626 s and 3584 MiB peak allocated](video.json). Boats are recognizable but sails and shoreline geometry distort. Single seed, no general quality conclusion.

![First frame](sail.png)

## Design and research

[llama.cpp](https://github.com/ggml-org/llama.cpp) handles token generation. The planner reads GGUF dimensions and estimates FP16 KV as four bytes times layers, KV heads, head dimension and tokens. It assumes standard attention, adds 768 MiB workspace and reserves 2 GiB for the OS. It selects the largest allowed power of two from 512 to 8192 under the model and RAM limits. This heuristic needs calibration. It refused a job during memory pressure and succeeded after the other process exited.

[Diffusers memory guidance](https://huggingface.co/docs/diffusers/optimization/memory) informed the offload policy. We use existing kernels and hooks. Our focus is explicit fit decisions, isolation and reproducible comparisons across tasks. Media jobs exit to release CUDA allocations. A single desktop worker queues jobs and reports failures. Desktop media and chat share a Windows byte lock. Automatic chat retries on CPU if CUDA inference fails. Diffusion can retry with sequential offload.

## Remaining release gates

Fourteen tests passed locally, including corrupt metadata, checksum rejection, resource budgets, Pareto selection and simulated CUDA failure. The Windows integration harness exercised the CPU setup option, queued chat and speech, and made an authenticated API request. The wheel ran GPU chat and short WAV recognition. CUDA setup used cached, hash-verified archives. Media setup installed a managed interpreter and CUDA packages.

SmolVLM-256M-Instruct identified the sailboat in sail.png, then repeated details and reached the generation limit. Whisper Tiny English reproduced the phrase from sample.wav. The [image-conditioned experiment](animate.json) fed 16 copies of offload.png to the AnimateDiff video-to-video pipeline at strength 0.8. One effective denoising step produced [16 decodable frames](animate.mp4) with subtle motion. No dedicated image-to-video model or character consistency claim.

Revisions d039ab0d4b9311b617e8ffec1d06c8464364aeb3 (SmolVLM) and 87c7102498dcde7456f24cfd30239ca606ed9063 (Whisper). Chat used llama.cpp b13171. Estimated KV matched the logged 224 and 288 MiB buffers on Qwen 1.5B and 3B. Total RAM estimates are heuristic.

Keep v1.0.0 gated. Still missing independent clean-machine testing, full GUI coverage, calibrated memory learning across architectures, a broad model registry, full security review and multi-hardware evidence. Media setup currently installs a combined environment. Only the first NVIDIA device is monitored. No sustained performance, long-context or broad quality study. The developer preview is unsigned.

## Recovery and setup checks

The [starter test](check_starter.py) runs the first-run dialog with an isolated model directory and requires CPU and CUDA runtimes. A new directory triggers the 491 MB download. The checkpoint digest is 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db. A cached file must match or setup refuses it.

The [allocation regression](check_oom.py) uses a real PyTorch CUDA out-of-memory exception under a process budget. The offload worker peaked at 1740 MiB and exited with a structured error. Sequential offload succeeded at 935 MiB, with a total elapsed time of 27.766 seconds across both attempts. This does not establish recovery for every architecture or exhaustion of system RAM.

## Community

Report reproducible bugs with OS, driver, free memory, workload and redacted logs. Never post tokens or private model paths. Use GitHub private reporting if enabled for sensitive findings. For changes, include a test and disclose benchmark settings.

Draft launch for r/LocalLLaMA or r/StableDiffusion after checking community rules: “SD 1.5 on a 6 GB laptop GPU: 658 MiB lower peak tensor allocation with an identical PNG.” Lead with raw logs, disclose authorship and ask for independent reproductions. No posts have been sent.
