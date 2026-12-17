# Development and backend integration

The Tk thread owns widgets. Dispatch work through a single executor and pass results back through the event queue. Protect chat and media admission with runtime.reservation. The Windows byte-range lock is released on process death.

A media backend runs in a separate Python process. Register the task explicitly, validate supported inputs, and provide a fixed entry point. Dynamic remote plugins are unsupported. Do not execute repository code. Use a safetensors model with an explicit loader. A worker may emit STAGE lines and must finish with a JSON record containing the mode, policy, dimensions and phase_elapsed_s_peak_allocated_MiB. Each pair is cumulative seconds and peak allocated tensor MiB since the preceding mark.

Only an actual CUDA allocation error should emit a final stderr JSON object with error set to cuda_oom and exit code 42. A supported diffusion job may retry once in a new process with sequential offload. Preserve all generation arguments. Add success, cancellation, timeout and non-OOM tests.

Run smoke.py with a local Qwen GGUF, repeat.py with the measured Qwen 1.5B model and an output prefix, and study_images.py with a local SD folder, scratch directory and output JSON path. To test in a disposable Windows guest use sandbox-check.cmd with read-only Input and a separate writable Results directory. No credentials belong in either folder.
