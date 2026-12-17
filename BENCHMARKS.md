# Memory and latency on one RTX 3060 Laptop

[Hardware](HARDWARE.md) · [Test boundaries](TESTS.md)

## Chat

Use repeat.py with Qwen2.5 1.5B Instruct Q4_K_M and llama.cpp b13171. Six threads, 8192 context, 128 output budget. Each policy gets one warm-up and three measured trials in rotating order. Wall time includes startup. Decode throughput excludes setup. Sampling can miss peaks and device readings include other processes.

| Policy | Median seconds | Decode tokens/s | Device MiB | Process tree RSS MiB |
|---|---:|---:|---:|---:|
| Direct batch 128 | 1.850 | 193.38 | 1845 | 1461 |
| Automatic batch 128 | 1.858 | 185.17 | 1845 | 1468 |
| 14 layers | 2.612 | 56.56 | 1313 | 1591 |
| Batch 512 | 1.848 | 193.02 | 1925 | 1474 |

[Current trials](cached.json) · [CSV](cached.csv) · [Before metadata caching](repeated.json). The matching configurations are close in elapsed time. There is no evidence of a general speedup. The separate [7B run](seven.json) used a smaller context and a different quantization.

## Images

study_images.py used SD 1.5 FP16, seed 42, 384 square, 12 steps, torch 2.8 cu126 and Diffusers 0.35.2. One warm-up and three timed trials per mode. [Trials](images.json) · [CSV](images.csv). All 12 PNG digests matched. Sequential offload saved 2055 MiB of peak PyTorch allocations at a cost of 7.34 seconds and 1336 MiB more sampled host RSS versus resident. CUDA context and external allocations are outside this metric.

[Process-limited OOM](retested.json) on the updated media lock took 57.563 s across two attempts. Compare PNG hashes only within that installation. [Earlier test](pressure.json) used different dependencies.

## Prediction

[Calibration study](calibration.json) trained on three 384 square observations. Held-out sizes were 320 × 512, 512 × 512 and 320 × 320. Mean absolute error rose from 149 to 151 MiB and mean absolute percentage error from 6.379% to 6.418% when transferring corrections. Two underestimates became one. The application now limits correction reuse to matching shapes and frame counts. The new restriction has no demonstrated general accuracy gain.

## Video

Single runs only. AnimateDiff worker measurements include model loading and exclude interpreter startup. [Square](video.json), [wide](wide.json) and [conditioned](animate.json) used PyTorch. Wan [boat](wan.json) and [cat](cat.json) used Vulkan with sampled device memory. Do not compare the two memory metrics directly. Decoding a file does not establish motion or subject quality.
