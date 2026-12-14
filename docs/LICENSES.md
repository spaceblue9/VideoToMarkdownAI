# LICENSES.md — License & redistribution audit (T502)

Audit date: 2026-12-11. Versions from `.venv` pip freeze + local binaries on the build machine.
Scope per blueprint: FFmpeg, mpv, CTranslate2, Whisper model weights, packaged dependencies.

## 1. Bundled into the executable (PyInstaller onedir, `scripts/build_windows.ps1`)

| Component | Version | License | Redistribution notes |
|---|---|---|---|
| PyInstaller (bootloader) | 6.20.0 | GPL-3.0 **with special exception** | Exception explicitly allows distributing the bootloader unmodified as part of a larger work. OK. |
| PySide6 (Qt 6) | 6.12.1 | LGPL-3.0 | Shipped as separate DLLs in `_internal/` (dynamic linking) — users can replace them, satisfying LGPL relink requirement. Include LGPL text + Qt notice in release package (T509). |
| ctranslate2 | 4.6.3 | MIT | Permissive — keep copyright notice. |
| faster-whisper | 1.2.1 | MIT | Permissive — keep copyright notice. |
| PyAV (`av`) | 16.1.0 | LGPL-2.1+ / GPL (build-dependent; binaries bundle FFmpeg libs) | Bundled via `--collect-binaries av`. Ship LGPL/GPL notice; binaries are unmodified from the wheel. |
| tokenizers | 0.22.2 | Apache-2.0 | Keep NOTICE. |
| httpx / httpx-sse | 0.28.1 / 0.4.3 | BSD-3-Clause | Permissive. |
| Jinja2 | 3.1.6 | BSD-3-Clause | Permissive. |
| keyring (+ Windows backend) | 25.7.0 | MIT | Permissive. |
| PyYAML | 6.0.3 | MIT | Permissive. |
| pefile / pywin32 / altgraph | build-time only | MIT / HPND-like / MIT | Build-time; pywin32 runtime import only via winreg-free paths — no runtime redistribution concern. |
| **ffmpeg.exe / ffprobe.exe** | BtbN Windows builds | **GPL-family build** (includes GPL components, e.g. x264/x265/libopus encoders) | **Critical item.** Shipped as separate unmodified executables, invoked as subprocesses (no linking) — our app code is NOT a derivative work. Obligation: provide source offer/link for the exact FFmpeg build (BtbN release page + source: https://github.com/BtbN/FFmpeg-Builds). Included in release notes (T509). Alternative if GPL is unacceptable: LGPL-only FFmpeg build (no x264/x265) — re-run `scripts/fetch_binaries.ps1` with the LGPL build. |
| **STT model** `faster-whisper-small` | converted from OpenAI Whisper small | MIT (Whisper weights are MIT) | Only bundled with `-IncludeModel`. Conversion tooling (faster-whisper) is MIT. OK. |

## 2. NOT bundled (user-installed, only launched)

| Component | Version | License | Notes |
|---|---|---|---|
| mpv | 0.42.0 (winget `shinchiro.mpv`) | GPL-2.0+ | The app never copies mpv; it only launches the user-installed executable. No redistribution obligation for us. |
| VLC | (optional fallback) | LGPL | Same — launched, never bundled. |
| torch | 2.10.0 present in venv | BSD-3 | **Not imported anywhere in `app/`** → PyInstaller does not bundle it. faster-whisper uses ctranslate2, not torch. |

## 3. Obligations checklist for release (T509)

- [ ] Ship `THIRD-PARTY-NOTICES` file: LGPL text (PySide6/Qt, PyAV), GPL source offer (FFmpeg build + link), MIT/BSD/Apache notices for all §1 components.
- [ ] Record exact FFmpeg build URL/commit in release notes so the source offer is unambiguous.
- [ ] Confirm no GPL code is linked into our Python code (verified: FFmpeg only via subprocess; PySide6 dynamic).
- [ ] Model weights: state MIT origin in release notes.

## 4. Decision needed from project owner

None blocking. FFmpeg GPL build is standard practice for shipped tools (subprocess isolation); if the
organization requires LGPL-only binaries, swap the build before release — no code change needed.