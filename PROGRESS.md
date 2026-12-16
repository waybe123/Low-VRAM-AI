# Validation record • developer preview

## Working paths

One Windows laptop, NVIDIA RTX 3060 Laptop 6144 MiB, 16088 MiB usable host RAM. Python 3.12.9, torch 2.8.0+cu126. Each JSON phase pair gives cumulative seconds after entering run and peak MiB allocated since the previous boundary. Imports, process startup and CUDA context costs are outside these numbers. No peak host RSS study yet.

* CPU Qwen2.5 1.5B Instruct Q4_K_M, llama.cpp 13171, 6 threads. Two batch trials gave 31.91 and 27.55 decode tokens/s. Same output, two sentences despite requesting three. 8192 context allocated, capacity not stress-tested. A packaged verification run answered two plus two correctly.
* SD 1.5 FP16 snapshot 451f4fe16113bff5a5d2269ed5ad43b0592e9a14. Resident and offload output SHA-256 9f9d157306fc99c581813dc392ef322c5df7cee437f9b4b2e934856a390bbb3a. [Remix](remix.json) used 2500 MiB. OpenCLIP ranked lighthouse first of three. Speech used Windows System.Speech.
* Only [AnimateDiff-Lightning 2-step](https://huggingface.co/ByteDance/AnimateDiff-Lightning) with SD 1.5 was tested for video. Adapter SHA-256 fbd62904484d3e0842aa6c2f12d919ef91bacac45d36b1a13ae1ba10b5da4fdd. An initial 384 square 8-frame run decoded but yielded severe artifacts. [512 square sample](sail.mp4) decoded to 16 RGB frames at 4 fps. [27.626 s and 3584 MiB peak allocated](video.json). Boats are recognizable but sails and shoreline geometry distort. Single seed, no general quality conclusion.

![First frame](sail.png)

## Design and research

[llama.cpp](https://github.com/ggml-org/llama.cpp) handles token generation. The planner reads GGUF dimensions and estimates FP16 KV as four bytes times layers, KV heads, head dimension and tokens. It assumes standard attention, adds 768 MiB workspace and reserves 2 GiB for the OS. It selects the largest allowed power of two from 512 to 8192 under the model and RAM limits. This heuristic needs calibration. It refused a job during memory pressure and succeeded after the other process exited.

[Diffusers memory guidance](https://huggingface.co/docs/diffusers/optimization/memory) informed the offload policy. We use existing kernels and hooks. Our focus is explicit fit decisions, isolation and reproducible comparisons across tasks. Media jobs exit to release CUDA allocations. A single desktop worker queues jobs and reports failures. No cross-process admission control or automatic OOM retry.

## Remaining release gates

Six unit and loopback tests pass locally. No independent security audit, clean-PC installation test, complete GUI automation or full competitive survey. Only the first NVIDIA card is monitored. No GPU text inference, VLM chat, transcription, image-conditioned video, learned predictions, Pareto search, profile optimizer, model installer, signed distribution or wheel yet. Paths persist, generations do not retain chat history. Media setup needs Python. API is experimental and single threaded. Keep v1.0.0 gated.

## Community

Report reproducible bugs with OS, driver, free memory, workload and redacted logs. Never post tokens or private model paths. Use GitHub private reporting if enabled for sensitive findings. For changes, include a test and disclose benchmark settings.

Draft launch for r/LocalLLaMA or r/StableDiffusion after checking community rules: “SD 1.5 on a 6 GB laptop GPU: 658 MiB lower peak tensor allocation with an identical PNG.” Lead with raw logs, disclose authorship and ask for independent reproductions. No posts have been sent.
