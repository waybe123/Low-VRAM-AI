# Third-party software

Project source is MIT. Dependency licenses and model terms remain separate. No model weights are included in the releases.

* [llama.cpp](https://github.com/ggml-org/llama.cpp) and GGML use MIT terms. Keep the upstream license and OpenMP notices with the Windows files.
* Python, Tk, Pillow, psutil and PyInstaller have independent terms. Inspect the portable notices directory and PyInstaller bootloader exception.
* [uv](https://github.com/astral-sh/uv), PyTorch, torchvision, Transformers, Diffusers, Accelerate, OpenCLIP and ImageIO are optional setup dependencies. FFmpeg build terms depend on the distribution. NVIDIA drivers and runtime components remain under their respective terms.
* Microsoft Visual C++ libraries are obtained separately via the pinned msvc-runtime wheel. Review [Microsoft runtime guidance](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
* [Qwen starter](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF), [SmolVLM](https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct) and [Whisper](https://huggingface.co/openai/whisper-tiny.en) list Apache-2.0. [SD 1.5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5) and [AnimateDiff-Lightning](https://huggingface.co/ByteDance/AnimateDiff-Lightning) list CreativeML Open RAIL-M. Check restrictions and any additional terms before use.
* Local model imports may have different terms. An exhaustive redistribution review remains open.
* Experimental [Wan](https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B) uses separate GGUF conversions, text encoder and VAE listed in catalog.json. Check the terms of each upstream distribution and [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) before use or redistribution.

* [LCM LoRA for SD 1.5](https://huggingface.co/latent-consistency/lcm-lora-sdv1-5) lists OpenRAIL++ terms. Review them and the underlying model license before use. The optional media environment installs [PEFT](https://github.com/huggingface/peft). Local adapters retain their owners' terms.
* [OpenCV](https://opencv.org/license/) provides optional CPU optical flow through opencv-python-headless. Review the distributed wheel notices and included codec terms.
