# Security and privacy

Report sensitive issues privately through GitHub Security Advisories if private reporting is enabled. Otherwise open a public issue asking the maintainer for a private contact without posting sensitive details.

Run as an ordinary user. Use an empty output folder you control. Choose trusted local models, executables and adapters. Never disable SmartScreen. This preview is unsigned. A checksum detects mismatches with the published bytes but does not establish publisher identity.

The model library requests explicit approval and verifies SHA-256 from a pinned manifest. Model import trusts local files. Do not share the application directory with untrusted writers. Media loading uses local files and safetensors. PyTorch and native decoders remain part of the attack surface.

Chat sends prompts through short-lived local files. Media workers inherit a temporary environment value. A local privileged process may still inspect these. Desktop Qwen2 chat retains recent turns in memory until reset or exit. New chat leaves active jobs running. Measurement history stores metrics and settings store model paths. Generated files can contain sensitive data. Network access is needed for setup and optional downloads. No inference server starts automatically. api.py binds to loopback and rejects browser origins, missing bearer tokens and oversized payloads. Never proxy it to a public address. Its single-threaded implementation is unsuitable for multi-user service.

Run audit.py to inspect pinned package versions against PyPI advisory metadata. A null entry means lookup failed. This cannot detect every vulnerable native component, malicious model or undisclosed defect.
Experimental Wan executes a separate Vulkan backend. Check its origin and the model sources in catalog.json. Media installation requires SHA-256 hashes for compatible Windows CPython 3.12 wheels, including the CUDA wheels. lock_wheels.py regenerates these pins from public package indices for maintainer review. Hashes do not establish publisher identity or audit packages already installed. The version audit excludes native backends and drivers.

The loopback handler checks origin and bearer headers before reading POST data. It requires one decimal Content-Length and UTF-8 JSON, rejects repeated field names and refuses prompts with unpaired surrogates. The socket timeout still permits a slow client to delay other local requests.

Before each llama or Wan launch, the runtime verifies the selected executable and adjacent DLLs against hashes derived from the pinned upstream archives. CPU packages may omit implementation DLLs for unused tools. Private Visual C++ libraries are checked before being added to PATH. Unexpected DLLs, linked files or digest mismatches stop the job. Restore the affected folder from a verified package. The checker does not authenticate the desktop itself or prevent concurrent file replacement. Driver libraries, system DLLs, Python extension modules and unrelated executables remain outside this check.

Maintainers can regenerate native_pins.py with python lock_native.py ARCHIVE_DIRECTORY CRT_WHEEL using the original b13171 CPU and CUDA archive names plus the pinned Vulkan archive saved as sd.zip. Review the resulting diff before updating the pins.

Image ranking accepts a local ViT-B-32 safetensors file. It loads tensors directly into the fixed architecture with strict key matching. This avoids checkpoint format autodetection. Imported weights and decoder inputs must still come from trusted sources. The catalog rejects linked download roots as well as linked path components.

For the starter model and backend archives the desktop uses default TLS certificate and hostname verification with additional CA certificates from the pinned certifi package. This covers fresh Windows installations with incomplete root stores. Update the package as part of release maintenance. Setup limits the compressed download size of CUDA, Vulkan and uv archives before writing each block, including responses without a Content-Length. SHA-256 and extraction checks still apply.
