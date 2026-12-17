# Running Qwen2.5 7B on a 6 GB laptop GPU with 24 layers offloaded

I built a Windows tool to estimate KV storage and choose layer counts. On my RTX 3060 Laptop, Q4_K_S at 2048 context decoded at 30.54 tokens/s. With a different 1.5B model, manually limiting offload saved 532 MiB of sampled device use and slowed the job from 1.85 to 2.61 seconds. I'd like to compare estimates against actual buffers on other cards. [7B log](https://github.com/waybe123/Low-VRAM-AI/blob/main/seven.json)

[Source](https://github.com/waybe123/Low-VRAM-AI) · [Download earlier Windows preview](https://github.com/waybe123/Low-VRAM-AI/releases/download/v0.2.0-preview/Low-VRAM-AI-Windows-x64-Portable.zip). Development results apply to source on main.
