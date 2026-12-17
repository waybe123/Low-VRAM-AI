# Stable release gate

Review date 2026-12-18. The code on main is an engineering build. Keep v1.0.0 closed until the remaining release-critical evidence is available.

| Area | Status | Evidence or gap |
|---|---|---|
| Hardware discovery | Implemented and verified | CPU RAM and first NVIDIA device on one laptop, local hardware export |
| First-run starter | Implemented and verified | 491,400,032 bytes, pinned digest, saved selection, CPU and CUDA answers in starter.log |
| Windows installation | Partially implemented | Online Sandbox, restricted PATH, missing CRT. Frozen Tk harness downloaded private runtime and Qwen, answered on CPU, recalled and reset context and checked 11 tasks. System session with automated approval. Independent interactive user validation pending |
| CUDA setup | Implemented but insufficiently tested | Frozen test harness downloaded CUDA and ran the initiating job. Clean consumer machine pending |
| Media setup | Implemented but insufficiently tested | Frozen test harness installed managed Python and ran queued Whisper inference. Existing package cache, host GPU driver |
| Model catalog | Implemented and verified | Original six selections on fresh Windows runners, LCM and four-step Lightning downloads tested locally, integrity checks, selection persistence and tokenizer resume. GPU media inference tested separately |
| Storage | Partially implemented | Output and model folder selectable. Backend location fixed. No second physical drive test |
| GGUF planning | Implemented and verified | KV cache calculation, Qwen2.5 0.5B through 7B. Hardware-specific fit estimates |
| CUDA hybrid inference | Implemented and verified | seven.json, 24 GPU layers at 2048 context, 30.54 decode tokens/s |
| Streaming and conversation | Partially implemented | Qwen2 session history and reset, eight-turn limit. Other architectures still use single-turn requests |
| Memory optimization | Partially implemented | Component and sequential CPU offload, VAE slicing and tiling, layer selection. Group offloading and transformer block swapping missing |
| Optimization search | Partially implemented | Batch trials and measured Pareto analysis. No exhaustive duration, context or resolution search |
| Calibration | Partially implemented | Local SQLite samples, median correction. Single-device SD validation only |
| Image generation | Implemented and verified | Text and image inputs, portrait test, same-seed allocation study. Limited model coverage |
| Inpainting and LoRA | Implemented and verified | SD 1.5 brush mask and LCM slider values 0.65 and 1.0. Other adapter families unverified. See CREATIVE.md |
| Video generation | Partially implemented | AnimateDiff Lightning and Wan 2.1 decoded to playable MP4. Artifacts and limited motion. Original filter measured on 11 saved videos. Adaptive version measured on five pairs. Experimental image conditioning uses video-to-video |
| Reference identity | Partially implemented | Still Keep tested on a cat with two adapters. Smaller motion and visible artifacts. No dedicated identity-preserving model |
| Vision | Implemented but insufficiently tested | SmolVLM visual question and caption. Structured extraction unverified |
| Speech | Partially implemented | Windows synthesis, English ASR, chunk timestamps and WAV playback via Windows. Long-form recognition errors. Multilingual recognition unverified |
| Scheduling | Implemented and verified | Serial desktop executor, cross-process byte lock, isolated workers |
| Recovery | Implemented and verified | Real controlled PyTorch OOM, one sequential retry and exact PNG equality. Other failures stop safely |
| Cancellation | Partially implemented | Process cancellation, download interruption, timeout and bounded retries tested. No general queued-job editor |
| Benchmark lab | Partially implemented | Repeated image and chat workloads, CSV/JSON, single-run video. Other modalities need repeated measurements |
| GUI | Partially implemented | Tk workflow, session log, settings, hardware, library, launch capture. Animated status, task navigation and short loop playback verified. High-DPI and smaller displays require broader testing |
| SDK, CLI, API | Implemented but insufficiently tested | Local inference and API checks. SDK is a functional API, not a complete plugin framework |
| Security | Partially implemented | Archive checks, hash-required media wheels, pinned catalog, localhost bearer checks, PyPI version audit. Pinned CPU, CUDA, Vulkan and CRT file checks. Complete native and transitive advisory review pending |
| Other hardware | Blocked by hardware or external limitations | No additional physical GPUs available. No community results claimed |
| Distribution | Partially implemented | Unsigned Windows build. Online guest setup tested as System. Independent consumer installation and release validation pending |
| Publication | Blocked by hardware or external limitations | Existing previews preserved. Stable gate remains closed |
| Launch | Partially implemented | Draft material only. No announcements sent |
| Cleanup | Blocked by hardware or external limitations | Deferred until stable publication and verification per project instructions |

A passing test only covers the stated case. No inference is made about untested cards, models, long context, other Windows releases or arbitrary local files.
