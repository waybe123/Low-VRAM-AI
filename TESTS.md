# Validation on 2026-12-17

Windows Python 3.12, python -m unittest -v. 26 tests, 26 passed, zero failures, errors or skips. The API regression was repeated 30 times separately after correcting connection resets. These repetitions are excluded from the count.

| Integration check | Observed outcome |
|---|---|
| smoke.py | Desktop CPU setup, queued chat and speech, authenticated loopback request |
| check_starter.py | Automated confirmation, [real download](starter.log), checksum, saved selection, CPU and CUDA chat |
| Model library | [Tokenizer resumed](resume.log) and cached files verified under a Unicode path |
| Media | [Vision, transcription and image workflows](integration.log). Longer speech sample contained errors |
| check_oom.py | [Real allocator failure](retested.json), child exit 42, one retry, identical image to uncapped baseline |
| Windows Sandbox | Earlier build ran CPU verification after private runtime repair in an offline guest. Interactive session failed with 0x80070520 |
| Version audit | [61 pinned versions](dependency-audit.json) returned empty advisory lists. See [scope](SECURITY.md) |

Integration checks require additional files, hardware or network access and are outside the unit suite. The [remaining gates](ACCEPTANCE.md) include an interactive clean install and a full network setup from the final executable.

In a new user directory with a system-only PATH, the installer module downloaded and verified the private runtime and both CUDA archives. The extracted Windows ZIP then produced a [CUDA answer](network.json). This used the existing host driver and an external starter model. A separate isolated CPU test gave correct answers before and after restart.
