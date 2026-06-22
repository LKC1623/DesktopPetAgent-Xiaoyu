# Clean Voice Subsystem Rebuild From v1.6.2 Design

## Background

The previous Gemini Live experiment proved that the SDK, API key, no-audio
handshake, text ping, and playback smoke paths can work. It also exposed a more
important integration problem: text chat, quick chat, legacy TTS, Gemini Live,
and mouse input became coupled through shared controller state.

The rebuild starts from `89680b0 v1.6.2 Add quick chat hotkey and themed reply
bubbles`. That baseline has stable text chat, quick chat, and left-button pet
dragging. The new voice subsystem is a clean rewrite, not a migration of the
old experiment.

## Non-Goals For The First Rebuild

- Do not copy the old `LiveVoiceController`, `GeminiLiveSession`,
  `GoogleGenAISDKLiveTransport`, `mouse_trigger.py`, or controller voice hunks.
- Do not restore Fake STT as a runtime path.
- Do not add QtTextToSpeech automatic assistant-reply reading.
- Do not add a Gemini real provider in Phase 0 or Phase 1.
- Do not open microphone devices, speaker devices, or audio files in tests.
- Do not add a mouse side-button hook until the text and Live contracts are
  independently tested.
- Do not allow Gemini Live failures to fall back to DeepSeek plus Windows TTS.

## Stable v1.6.2 Baseline

The stable baseline has these responsibilities:

- `ChatWindow.send_current_message()` emits text from the main chat input.
- `QuickChatWindow.submit_current_message()` emits text from the quick chat
  input.
- `AppController` submits both sources to the existing text provider path.
- `GlobalHotkeyManager` owns `Ctrl+Alt+Space` for quick chat only.
- `DesktopPetWindow.mousePressEvent`, `mouseMoveEvent`, and
  `mouseReleaseEvent` own left-button dragging.
- There is no voice controller, Gemini Live provider, audio capture, audio
  playback, legacy speech output controller, or global mouse hook.

## Required Architecture Boundaries

### Text Chat Chain

```text
ChatWindow / QuickChat
-> TextChatController
-> text provider
-> text bubbles
```

Rules:

1. Main chat and quick chat are always text inputs.
2. `source` only records origin, such as `chat_window` or `quick_chat`.
3. `source` never changes the message type.
4. Text messages never enter `LiveConversationController`.
5. Assistant text replies are displayed as text by default.
6. Live state must not reinterpret text while listening, speaking, errored, or
   closed.
7. Live errors must not disable or change the text chat path.

### Gemini Live Chain

```text
Ctrl+Alt+V / pet voice button / later mouse side button
-> LiveConversationController
-> AudioCapture
-> GeminiLiveSession
-> AudioPlayback
```

Rules:

1. Live commands never call the text chat send entry.
2. Gemini Live is a bidirectional session provider, not a TTS provider.
3. Microphone PCM belongs only to the current Live session.
4. Gemini response audio belongs only to the Live audio player.
5. Gemini audio is never routed into QtTextToSpeech.
6. Gemini Live failures stop Live and surface a safe error.
7. No shared boolean may alter another entry point's semantics.

### Legacy TTS Boundary

QtTextToSpeech is legacy/manual only. It must not be a global listener for all
assistant replies.

Forbidden behavior:

- automatically reading every assistant text reply;
- reading Gemini Live audio responses with Windows TTS;
- letting Windows TTS and Gemini Live playback speak at the same time;
- marking quick chat text as a voice transcript;
- using legacy TTS as an automatic fallback when Gemini Live fails.

### Input Entry Contract

1. Main chat send button sends text only.
2. Main chat Enter sends text only.
3. `Ctrl+Alt+Space` opens or focuses quick text chat only.
4. Quick chat submit sends text only.
5. `Ctrl+Alt+V` controls Live only.
6. Future pet voice button controls Live only.
7. Future mouse `XBUTTON2` controls Live only.
8. Left mouse button controls pet interaction and dragging only.

## Phase 0 Text Contract

The first implementation step is to lock the text path before adding any voice
code. A small text-only entry should exist, such as:

```python
_submit_text_message(text: str, *, source: TextMessageSource) -> None
```

This entry must reject unknown sources and must not import voice, Gemini, TTS,
audio, or mouse-trigger modules. Existing UI code may continue to live in
`AppController` until a later split, but the boundary must be testable.

## Phase 1 Provider-Neutral Live Core

The first voice code is a new package, independent of the old experiment:

```text
app/voice/
    __init__.py
    contracts.py
    state.py
    controller.py
    fakes.py
```

The package contains only a provider-neutral state machine and fake
dependencies. It does not import Gemini SDK code, QtMultimedia, QtTextToSpeech,
or mouse-trigger code.

Suggested state names:

```text
disabled
idle
starting
listening
speaking
stopping
error
closed
```

### LiveConversationController

Responsibilities:

- manage Live lifecycle and state transitions;
- connect capture, session, and playback dependencies;
- emit Qt signals for UI state without touching QWidget objects directly;
- ignore late async events from old sessions;
- release capture, session, and playback on stop, close, error, or shutdown;
- make `stop()` and `shutdown()` idempotent.

It must not know about DeepSeek, chat bubbles, chat history, quick chat, or
legacy TTS.

### LiveConversationSession

The provider boundary expresses:

- `connect()`;
- `send_audio(bytes)`;
- `interrupt()`;
- `close()`;
- `connected`;
- `audio_received(bytes)`;
- `interrupted`;
- `error_occurred(str)`;
- `closed`.

Phase 1 only ships a fake implementation.

### AudioCapture

The capture boundary expresses:

- `start()`;
- `stop()`;
- `audio_chunk_available(bytes)`;
- `error_occurred(str)`.

Phase 1 only ships a fake implementation. Later real capture must output raw
signed 16-bit PCM, 16 kHz, mono, little-endian.

### AudioPlayback

The playback boundary expresses:

- `play_chunk(bytes)`;
- `stop()`;
- `close()`;
- `error_occurred(str)`.

Phase 1 only ships a fake implementation. Later real playback must accept raw
signed 16-bit PCM, 24 kHz, mono, little-endian.

## Qt Thread And Lifetime Strategy

- Worker callbacks must not directly manipulate QWidget instances.
- UI notifications cross into Qt through signals and queued delivery where
  needed.
- Controller state changes happen through one owner object.
- Provider, capture, and playback objects are released when their owning
  session closes.
- Late events from a closed or replaced session are ignored.
- Exceptions from fake or future worker callbacks are caught and surfaced as
  safe error states.

## Audio File Rule

No phase writes `.wav`, `.mp3`, `.pcm`, `.ogg`, `.m4a`, `.flac`, or other audio
files unless a later explicit export feature is designed and approved. Smoke
tests may count chunks and bytes in memory only.

## Privacy And API Key Boundaries

- Automated tests never read real `.env` files or real API keys.
- Real Gemini access is only allowed in explicit manual smoke scripts with
  visible confirmation flags.
- API keys are read only from local environment or local `.env` in those manual
  scripts.
- Logs and diagnostics may include safe counters and short sanitized error
  reasons.
- Logs and diagnostics must not include API keys, PCM contents, raw provider
  JSON, headers, profile data, prompts, or chat history.

## Mouse Trigger Strategy

The old low-level `WH_MOUSE_LL` hook is not reused. The future mouse side-button
phase starts from a new design, preferably passive Raw Input or a safe Windows
message observer. It must:

- never consume original mouse events;
- avoid foreground or fullscreen checks on ordinary mouse movement;
- toggle Live only on the configured side-button command;
- remain disabled until tests cover pass-through and drag behavior.

## Implementation Phases And Rollback Points

### Phase 0: Lock Text Chat Contract

Add tests proving main chat and quick chat are text-only and unaffected by Live.
Rollback point: revert the text-contract commit.

### Phase 1: Provider-Neutral Live Core With Fakes

Add the new `app/voice/` package and offline state-machine tests. Rollback
point: revert the Live-core commit without touching text chat.

### Phase 2: QtAudioCapture And QtAudioPlayer

Add real Qt audio boundaries with fake-device tests. Rollback point: disable the
real adapters while keeping fake core tests.

### Phase 3: New GeminiLiveSession

Implement Gemini session and transport boundaries from scratch. Rollback point:
switch provider selection back to fake.

### Phase 4: Independent Real Smoke Scripts

Add manual-only smoke tests for handshake, text ping, and playback. Rollback
point: remove scripts; app runtime remains fake or disabled.

### Phase 5: Wire Ctrl+Alt+V And Pet Voice Button

Connect Live commands to UI entry points only after core and provider tests pass.
Rollback point: disconnect the command wiring.

### Phase 6: Privacy Prompt, Timeout, And Error Recovery

Add explicit user consent, session duration limits, manual stop, and safe error
copy. Rollback point: disable Live entry points.

### Phase 7: Mouse Side-Button Passive Listener

Add a fresh side-button observer after drag and pass-through tests exist.
Rollback point: disable the listener through local config.

### Phase 8: Voice Selection And Experience Polish

Add voice selection and experience tuning after the audio and lifecycle paths are
stable.

## Acceptance Criteria For This Round

- The two rebuild documents describe a full rewrite, not migration.
- Text chat tests pass before and after Phase 1.
- The new Live core has only fake dependencies.
- No Gemini SDK, Qt audio device, QtTextToSpeech, or mouse hook is introduced.
- Protected memory, asset, skill, secret, and audio files remain untouched.
- The rebuild worktree remains isolated from the archived experiment branch.
