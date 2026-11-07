# Third-Party Notices

## Kokoro ONNX runtime

The app uses `kokoro-onnx`, licensed under MIT:
https://github.com/thewh1teagle/kokoro-onnx

## Kokoro speech model and voices

The bundled Kokoro model is distributed under Apache License 2.0. The bundled
ONNX exports and voice pack are published by the `kokoro-onnx` project:
https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1

The upstream model card and license are available at:
https://huggingface.co/hexgrad/Kokoro-82M

## Bundled Router and browser dependencies

Herald is distributed under AGPL-3.0-or-later. Its provider layer includes
pal-mcp-server-derived code under Apache-2.0, and its Pi interface uses the upstream
MIT-licensed Pi runtime. See Herald's included licenses and third-party notices.
Kapture (MIT): https://github.com/williamkapke/kapture
Microsoft Playwright MCP (Apache-2.0): https://github.com/microsoft/playwright-mcp
PyWinpty (MIT): https://github.com/andfoy/pywinpty

Browser MCP packages and Chromium are installed from their upstream distributions during setup; their license files remain in the installed packages. Node.js is used from the device when available, otherwise its official Windows LTS archive is downloaded and checksum checked; its license remains in that archive.

Browser MCP dependencies are pinned in `browser-mcp/package-lock.json`, including
the patched Zod version. The bundled canvas uses Mermaid (MIT), Lucide (ISC), and
KaTeX (MIT); their upstream licenses are included beside the vendored files.
Mermaid is rebuilt from its published dependency-externalized core with patched
runtime libraries. Its build manifest records the exact bundled versions and
notices; the reproducible build recipe is in `tools/renderers` in the source.

Optional g4f API/GUI dependency: gpt4free 8.5.9, GPL-3.0, installed from PyPI during setup. Upstream source and license: https://github.com/xtekky/gpt4free. curl_cffi is installed as its browser-compatible HTTP transport.

## Live transcription dependencies

The optional/local transcription path uses faster-whisper 1.2.1 (MIT) and
PyAV (BSD-3-Clause). Their upstream notices and dependency licenses remain
in the installed Python distributions. PyAV builds use FFmpeg; preserve the
FFmpeg license and build configuration supplied with the selected PyAV wheel.
These Python/model dependencies are installed during setup or first use rather
than embedded in the application source archive.

- https://github.com/SYSTRAN/faster-whisper
- https://github.com/PyAV-Org/PyAV
