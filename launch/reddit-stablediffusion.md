# SD 1.5 on a 6 GB RTX 3060 Laptop with 935 MiB peak tensor allocation

I compared three Diffusers policies in my Windows app. On a 384 × 384, 12-step job, sequential offload cut peak tensor allocation from 2990 to 935 MiB. The PNG hash stayed the same across 12 runs. Median time rose from 12.94 to 20.28 seconds and host RSS increased. How does this compare with your card? [Data](https://github.com/waybe123/Low-VRAM-AI/blob/main/images.csv)

[Source](https://github.com/waybe123/Low-VRAM-AI) · [Download earlier Windows preview](https://github.com/waybe123/Low-VRAM-AI/releases/download/v0.2.0-preview/Low-VRAM-AI-Windows-x64-Portable.zip). Development results apply to source on main.
