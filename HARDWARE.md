# Tested hardware

Windows x64, Intel Core i7-12700H, 16,088 MiB usable RAM, NVIDIA RTX 3060 Laptop 6,144 MiB. Only the first NVIDIA device is monitored. Display and background use reduce free memory. A compatible driver is required for acceleration.

CPU GGUF chat also ran in an offline Windows Sandbox guest. CUDA chat and PyTorch media ran on the host. Experimental Wan used Vulkan on the same NVIDIA card. Other VRAM capacities, Intel and AMD graphics, multiple GPUs and a second physical storage volume remain unverified.

Start with the Qwen starter. Reduce context or GPU layers for chat if necessary. For images try sequential offload and smaller dimensions. Leave host memory free for CPU weights. Planning estimates cannot guarantee a fit. See [measurements](BENCHMARKS.md).
