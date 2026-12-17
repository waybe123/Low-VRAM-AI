# Troubleshooting

* **Windows cannot start chat.** Extract the full ZIP. Open Setup and install Visual C++ support if offered. The helper installs three verified DLLs only under the current user's app data. Alternatively use the [official Microsoft x64 runtime guidance](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). No security settings need changing.
* **No CUDA device.** Check the NVIDIA driver and free VRAM. Use CPU for chat or Windows speech. CUDA media requires a compatible NVIDIA device.
* **Setup stopped.** Keep 14 GiB available for the media environment. Retry the same installer and inspect the session log. Package installation may finish its current step before stopping.
* **Interrupted model download.** Select the same model and storage location. Valid partial responses are resumed. When a server ignores Range the file is restarted. Existing mismatched files are preserved. Choose another location.
* **Out of memory.** Close idle jobs. Only the diffusion worker retries sequential offload. Output dimensions are preserved. To reduce size or frames, explicitly select a different configuration and queue a new job.
* **Video looks wrong.** Wan and AnimateDiff are experimental. Review the examples before downloading. A playable container does not imply good motion or prompt adherence.
* **No subtitles.** Transcription exports TXT and segment-level SRT beside the selected output. English models may split phrases at 25-second boundaries. Check words and timing manually.
