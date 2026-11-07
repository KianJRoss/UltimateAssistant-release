# 0.4.7 — Terminal, editors, study, voice and news

- Pi terminal turns use UA conversations and native CLI agents with task/quota routing, native and module tools, source-device context, images and cancellation.
- Stream native commentary into the terminal while work runs, separate from the final answer.

- Use the assistant from a terminal with `ua`, or register its ACP interface with supported editors.
- Choose direct reading or guided study, with source-linked progress and configurable listening time for spoken answers.
- Capture Linux PipeWire meeting/lecture audio into rolling notes using the configured Router SDK or local faster-whisper.
- Browse a local AI news archive and inbox. The standalone reader defaults to localhost; morning docket delivery is opt-in. Feed excerpts remain distinct from independently verified reporting.
- Retain the 0.4.6 device pairing, saved-chat organization, Windows compatibility and database cleanup fixes.
- Late retries of already accepted phone requests remain idempotent after their deadline, preventing duplicate replies.

Known limits: live session capture currently requires Linux PipeWire. New remote audio transcription requires a compatible Herald SDK; local faster-whisper is the fallback. Windows/macOS live capture and authenticated remote news-reader hosting are not implemented. Android continues on its separate release channel.

# 0.4.6 — Devices, saved chats and Docker

- Refreshed the web app and settings around the conversation, with saved-chat search, pinning and Active/Settled views.
- Added Settings → Devices for phone invitations, connected-device status, revocation, and explicit computer approvals. Computer approval requires Herald 0.4.4 on both peers.
- Returning users keep their existing setup and pairing instead of being sent through first-time onboarding again.
- Added task attention/review, capability declarations, and optional portable context for supported providers.
- Linux, Windows and Docker install methods belong to this release. The Android app is released separately.
- Uses Herald 0.4.4 with updated Pi dependencies and encrypted, directional computer grants.

Known limits: Android saved chats are read-only previews. Dedicated GitHub project chips, tool-selection controls, and swarm/loop controls are still planned. Containers require separate configuration for host desktop access and provider CLI logins.

# 0.4.5 — Herald license attribution

- Setup installs Herald 0.4.3, which includes the Apache 2.0 license and attribution for its pal-mcp-server-derived code.

# 0.4.4 — Conversation-first web app and 40-question parallel turn surmise

- Redesigned the web app around the conversation on desktop and phone, with a one-line header and a tabbed settings panel (Voice, Tasks, Memory, Apps, School when installed, Accounts, About). Setup detects local Ollama or LM Studio models automatically and keeps connected accounts first.
- Three-tier Quick decisions split:
  - **Parallel hosted decision APIs (`Jev`, OpenRouter `/api/v1/systemone`, OpenAI `/v1/decisions` `gpt-6-luna`, Perplexity `pplx-decider-v1.2`, Liquid `d1.1`, Cloudflare `clef`)**: `surmise_turn` asks a 40-question wide semantic surmise (`turn_surmise`) in one request to settle specialist routing, tool necessity, the background commitment gate, and a privacy-safe semantic brief. In a synthetic test of 12 prompts run twice, recorded median times for Jev, OpenRouter Jev, Liquid, and `pplx-decider-v1.2` ranged from 159 to 319 ms; Jev and `pplx-decider-v1.2` each got 24/24 correct with no LLM fallbacks.
  - **Local sequential decision models (`tev1` on Ollama / `llama.cpp`)**: Keeps the lean 5-question specialist routing module plus the 1-question `commitment_gate` (median 27 ms and 16/16 correct in the recorded test) so single-GPU latency stays fast.
  - **Default BYOK (`llm` route)**: Uses your connected AI account and deterministic rules with zero decision-model calls.
- Uses Herald 0.4.2, which adds native OpenRouter `/api/v1/systemone` support, `batch_mode` (`parallel` vs. `sequential`) discovery, and a 400-question batch limit.

# 0.4.3 — G4F accounts marked as a gray area

- The g4f account card now says plainly that G4F reaches providers through their websites rather than their
  official APIs, and that a provider may limit, block or ban an account used this way, at your own risk.
- Uses Herald 0.4.1, which shows the same notice in its dashboard and command line.

# 0.4.2 — Rollback on Windows

- Rolling back an update on Windows returns to the previous version at the next sign-in: a selected update no
  longer takes over the sign-in launcher.

# 0.4.1 — Updates on Windows

- Updating on Windows works: the desktop overlay's environment now lives in a short folder, clear of Windows'
  260-character path limit, which an update's folder exceeded (and long usernames could on a fresh install).
- Everything in 0.4.0 below.

# 0.4.0 — Any AI account, reminders that know when to speak up

- Use any AI account: a subscription CLI, an API key or a local model. The assistant picks a model for
  conversation, quick tasks and heavy work from what each connected account can do, so a single API key
  now does everything. Set your own order with `model_preferences` in settings.json.
- Reminders weigh how much something matters, whether you already said "Got it", whether you're at a
  screen, and travel time: things that matter are heard about earlier and count down to when to leave;
  routine tasks and chores never take over the screen or speak; a busy moment arrives as one summary card
  where you can tick off what's done. Pushback while gaming only happens for things that matter.
- Optional mixed Quick decisions mode: your AI model always does the work, and a small decision model
  (Jev, or tev1 locally) answers only quick yes/no checks that measured at least 90% correct and no slower,
  like which specialist handles a message. Routing now asks clear questions per specialist.
- A confidently matched saved skill with nothing to fill in runs without an extra model call.

## Linux desktop interaction


- Generate Kokoro speech locally on capable desktop nodes, reuse the loaded speech
  worker, preserve shared voice preferences, and fall back to server speech. Add
  stage timings to native status and logs for response-latency diagnosis.

- Validate microphone WAV data after stopping capture; accept PipeWire's exit
  code 1 only after an intentional stop, while rejecting empty or failed captures.
- Resolve browser dependencies on Linux as well as Windows, and offer an opted-in
  device browser without saving a fixed Chromium revision path in settings.

- Native PipeWire voice invocation uses the existing assistant's transcription,
  conversations, agents, memory and speech, with optional text access and no Pi.
- Fix browser requests through device proxies, include device context on chat,
  and expose device-local module management over the node link.
- Route satellite canvas output to the named device and respect signal/canvas/
  native voice opt-outs.

# 0.3.2 — The phone app

- Pair an Android phone (8.0 or newer): ask the assistant to pair your phone, scan the code it shows, and the phone gets the same conversation, voice and the assistant's canvas. The assistant can act on the phone when you allow it (open apps, read and use the screen, files). On the computer itself, the assistant and its Herald Router run locally on the same machine with no Tailscale required; optional Tailscale lets a paired phone reach the computer away from home too. Get the app from the releases page; the assistant gives you the link when pairing.
- When the assistant finishes some work but forgets to write the answer, it's asked once to sum up instead of the turn failing.

# 0.3.1 — Your changes survive updates

- The assistant keeps its released core, this device's setup, and what you built apart. Updates replace only the core; your own agents, skills, scripts and modules, and what was done to set up this device, stay.
- It checks at start whether the core was changed and says so: changing the core on purpose can make updates unreliable. When it finishes setup on your device, it records each fix and re-checks them after an update.
- When something needs a change to the assistant itself, or you've built something others could use, it can write it up and, if you choose, send it to the developer after showing you exactly what would be sent.
- Guided-test results for the newer features (reminders, free time) are accepted by the support server again.

# 0.3.0 — Proactive help, modules on demand, Herald as its own product

- It keeps track of what you have to do: plans you mention in chat are noted (you'll see a "Noted" card), and you're reminded ahead of time, more insistently as things get close. When you're on something else near a deadline, it nudges you to switch.
- Ask when you're free: it checks your appointments, time blocks and outings.
- Optional features are separate downloads, installed only when needed: school and studying (flashcards with spaced repetition, Canvas or Moodle), Android phone control, Windows controls (sound, brightness, windows, power), screen vision, Windows app control, documents and research, budgeting, calendar, Obsidian and more.
- Herald, the Router the assistant runs on, now installs as its own product from its public release, each package checked against its published checksum.
- Includes everything from the 0.2.4 candidate below.

# 0.2.4 — Guided updates and optional feature feedback

- After setup, a new version offers an explanation and optional guided tests. Try features one at a time, record worked/blocked/skipped, skip a version, or defer the offer. Reopen the tour from Settings and tools.
- Separately offers diagnostics sharing with report preview, one-time send, daily opt-in, decline and snooze choices. Declining is remembered. An expanded report requires renewed consent before automatic sharing resumes.
- Reports include only fixed feature IDs/status choices alongside version and activity timings. Test conversations, free-form notes, files, screenshots and credentials are excluded.
- Windows MCP bridges gain a process-local memory cap and avoid the SDK warning-replay path that can grow without bound.

This is a friend-test candidate. Guided tests use your connected AI only when you choose to try them; results are your assessment, not an automatic success claim.

# 0.2.3 ? Friend-test update

- Preview support reports before sending. Reports now contain versions and fixed action status/timing fields; free-form labels and backend names are excluded.
- Optional daily diagnostic sharing is off by default on every installation. Enable it explicitly after reviewing the report and destination; turn it off at any time. Manual download and one-time send remain available.
- Reports go to the configured private support receiver, not GitHub issues. No chat, prompts, files, paths, account names, credentials, screenshots or raw logs are sent. The receiver sees the network IP. Turning sharing off stops future sends; it does not delete already received reports.
- Windows bundles now include the required canvas renderer and all seven optional module packages. Modules are installed only when requested.
- Keeps native Antigravity model inventory/quota fallback available and accepts recovered tool errors when the native run ultimately succeeds.
- Includes Herald's required native CLI gateway, prompt transport, device relay and delegated-job modules; checks their presence before building.

This is a friend-test prerelease, not a general availability release. Existing sign-in, voice, browser, memory, study and optional integration features remain available for testing. Provider sign-in and optional account connections happen on the user's device.

# 0.2.2 ? Friend diagnostics update

- Timestamped assistant action history remains visible after completion and after reopening a conversation.
- Diagnostic download and explicit upload include version, backend and action timings, excluding chat text, credentials and raw provider logs.
- Support upload destination is supplied by release-channel metadata or per-user configuration.
- Launch at Windows sign-in, with an opt-out and duplicate-launch protection.
- Voice preferences persist in user data; installed Kokoro runtime is detected automatically.
- Antigravity can fall back to an available model in another quota group after a confirmed quota failure, before native tool actions have started.
- Simple device actions are directed to connected tools immediately; independent complex work uses available native subagents or a verified swarm, and ongoing requests use available scoped loops.

A diagnostic report is sent only when the user presses Send diagnostics. This update does not provide remote control of the user's machine.

# Ultimate Assistant 0.2.1 ? friend-test release

This release is intended to be sent to a friend for practical testing and feedback.

- Onboarding first asks whether to use a subscription or an API key, discovers available providers, guides login, and verifies the account.
- After verification, the app automatically sends **Help me set up my assistant.** The assistant asks questions, performs technical setup with its native CLI tools, and guides necessary user actions.
- Core setup covers browser automation, vision, and Windows control. External app/account connections are optional and set up only when requested.
- CLI providers retain their full native harness and tools. Scoped Herald MCP tools extend them. Unattended calls use the installed providers' supported full-permission flags.
- Antigravity responses are assembled correctly. Empty replies and tool failures are reported with native diagnostics and useful partial progress retained for continuation.
- Saved connection changes can trigger one automatic fresh native turn for verification.

## Browser and screen tools

- **Kapture** is the recommended option for sharing a connected Chrome/Chromium tab with the assistant, including richer page context. Install its extension and connect the intended tab when requested.
- **Vision MCP** provides a visual view of the screen, including an open browser, when richer browser context is unnecessary.
- **Playwright MCP** provides a separate browser for full assistant-controlled browser automation.
- **Windows control MCP** provides desktop interaction tools. The assistant guides enabling the appropriate access.

## Current test scope and limitations

The packaged Windows installation completed in isolated user and installation folders. Regression checks passed. Native provider calls, shell tools, and scoped MCP calls were exercised in the private preview. This is an initial friend-test release; upstream provider/network errors, protected native configuration, and MCP discovery/session failures can pause a setup turn. These failures are reported and progress retained, rather than treated as completed setup. A provider subscription, account permissions, browser extension connection, and any optional app authorization remain user-specific. No accounts, credentials, test state, or developer environments are supplied.

Public HTTPS updates use checksum verification and keep previous installations available for rollback. The previous v0.2.0 release remains available.

# Ultimate Assistant 0.2.0

The Windows installer includes a separate local Herald Router. Launch the desktop shortcut to start both services on loopback. Connect Antigravity or Codex through Herald's existing login flow. The Windows Antigravity terminal uses a Windows pseudoterminal.

Kapture and Microsoft Playwright MCP are available independently or together. Install the Kapture Chrome extension and enable its connection toggle on a tab in Chrome or a Chromium browser. Playwright uses a separate profile. Vision is bundled and optional. Setup reports tool discovery failures as blocked and missing extension connections as waiting.

The assistant leads machine setup using the active provider's native tools and official instructions. Account sign-in, MFA and browser extension approval happen on the user's device. Setup conversation history persists across continuation.

Updates download from the public release repository over HTTPS, verify SHA-256, install in a separate version directory, perform an isolated import check, and retain the previous installation. Automatic checks are enabled in App updates. Git and GitHub accounts are not required on the user's device.

Internet is required for dependency installation and provider use. Model subscriptions and optional connector accounts are supplied by the user. Kapture without a connected extension tab is waiting, not a completed browser connection. Real provider OAuth and school portal access are user onboarding steps; delivery tests use synthetic data.

Official browser instructions: https://github.com/williamkapke/kapture and https://github.com/microsoft/playwright-mcp.

Provider setup also discovers Herald?s supported Claude and Antigravity profile login options. The secure API-key form stores Windows-encrypted secret references and supports OpenAI, Gemini, Anthropic, OpenRouter, DeepSeek, xAI and compatible endpoints. Saved credentials are unverified until an actual provider test succeeds.

Optional g4f 8.5.9 runs locally, with a separate worker and session directory per user-created account. ChatGPT session capture reuses Herald?s protected Kapture flow; other providers can use the native g4f interface or import their own HAR/cookie export. Imported or captured sessions require restart and a successful provider test. Provider availability, model access and subscription eligibility depend on the provider and account. No browser sessions or accounts are supplied with the installer.
