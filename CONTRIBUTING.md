# Contributing

Reproduce the issue with a public model and a synthetic prompt. Omit private paths, transcripts and tokens. For download issues include the file size and status code. For memory issues include free memory before launch, the selected device and phase.

Use a Python 3.12 virtual environment on Windows. Install requirements.txt and run `python -m unittest -v`. Build from a clean checkout with build.ps1. Review [the developer notes](DEVELOPING.md) before changing the process protocol.

A performance change needs an equivalent baseline, warm-up policy, raw timings, device and host memory units, and at least one failure case. Disclose changes to model weights, context, precision, seed, quality or output dimensions. Never commit model weights, home directories or generated credentials.
