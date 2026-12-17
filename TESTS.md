# Validation on 2026-12-17

Windows Python 3.12, python -m unittest -v. 48 tests, 48 passed, zero failures, errors or skips. The API regression was repeated 30 times separately after correcting connection resets. These repetitions are excluded from the count.

| Integration check | Observed outcome |
|---|---|
| smoke.py | Desktop CPU setup, queued chat and speech, authenticated loopback request |
| check_starter.py | Automated confirmation, [real download](starter.log), checksum, saved selection, CPU and CUDA chat |
| Model library | [Tokenizer resumed](resume.log) and cached files verified under a Unicode path |
| Media | [Vision, transcription and image workflows](integration.log). Longer speech sample contained errors |
| check_oom.py | [Real allocator failure](retested.json), child exit 42, one retry, identical image to uncapped baseline |
| Windows Sandbox | Earlier build ran CPU verification after private runtime repair in an offline guest. Interactive session failed with 0x80070520 |
| Version audit | [63 pinned versions](dependency-audit.json) returned empty advisory lists. See [scope](SECURITY.md) |

Integration checks require additional files, hardware or network access and are outside the unit suite. The [remaining gates](ACCEPTANCE.md) include an interactive clean install and a full network setup from the final executable.

In a new user directory with a system-only PATH, the installer module downloaded and verified the private runtime and both CUDA archives. The extracted Windows ZIP then produced a [CUDA answer](network.json). This used the existing host driver and an external starter model. A separate isolated CPU test gave correct answers before and after restart.

## First run and model downloads

[Three fresh Windows runners](https://github.com/waybe123/Low-VRAM-AI/actions/runs/50033210205) built a test-only PyInstaller entry point importing desktop.py. gui_check.py invokes actual Tk buttons and supplies dialog consent. The starter downloaded and answered a question on CPU. The library reused Qwen. Whisper, SmolVLM, SD 1.5, AnimateDiff and all three Wan files downloaded into empty profiles. The motion selection reused the verified base. Saved paths and hashes were checked. The separate production EXE is tested twice with --verify in the standard workflow.

[Local installer results](gui-install.json) used a fresh profile, system-only PATH, existing driver and uv package cache. The frozen Tk harness supplied a local GGUF, the Whisper directory from a fresh library run and sample.wav. A transcription request installed managed Python and CUDA media packages, then transcribed the WAV. A chat request installed both CUDA archives and answered on 25 GPU layers. This covers the worker and GUI callbacks, with automated file selection and confirmation. No clean consumer GPU desktop was available. Hosted runners have preinstalled development tools and no tested GPU.

## Editing and encoding

check_creative.py invokes the desktop with a temporary settings path, paints a mask with Tk mouse events, verifies exact protected pixels and runs LCM. check_encoding.py compares decoded RGB against the same generated frames. See [the results](CREATIVE.md). After installing PEFT 0.22.0, the [real OOM test](samples/creative-oom.json) again recovered in one retry. Both attempts took 34.594 s combined. The final hash matched uncapped inference.

## Windows isolation and hardening

A fresh offline Windows Sandbox (10.0.26100.10075, 1024 × 768) ran the extracted production EXE twice with a staged starter and private CRT wheel. The system-only PATH had no Python. The first separate frozen UI test passed chat and recall but failed image control visibility. After adding a scrollable workspace and processing pending Tk events the second guest passed all 11 task checks, starter, reset and cached Qwen selection. Both ran as System in a non-interactive session. This does not cover a normal account, SmartScreen prompts or live downloads in the guest. Subsequent changes cover the optional filter, loading strategy and video controls. This Sandbox run predates these changes. The guest did not run the GPU path.

A new local user directory installed media dependencies with required hashes, a shared uv cache and the existing driver. A separate deliberately incorrect psutil digest was rejected. Archive tests cover links, reserved names and case collisions. Loopback tests reject duplicate authentication, ambiguous length and browser requests. Native security review remains incomplete.

Run check_motion.py with the media interpreter for five additional checks. An initial identical-input test found a one-level RGB difference. Exact neighbor matches now bypass optical flow. All five passed after the change. [Methodology](MOTION.md).
