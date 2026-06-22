# Clean Voice Subsystem Rebuild From v1.6.2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the voice subsystem from the stable v1.6.2 text-chat baseline while keeping text chat, Live audio, legacy TTS, and triggers isolated.

**Architecture:** Phase 0 locks the text-only contract. Phase 1 adds a provider-neutral Live core with fake capture, session, and playback. Later phases add Qt audio, Gemini, UI wiring, and mouse side-button support one boundary at a time.

**Tech Stack:** Python, PySide6 signals, pytest, existing text provider abstraction, future QtMultimedia, future optional `google-genai`.

---

## File Map For This Round

- Modify: `app/controller.py`
  - Adds a text-only submission entry and keeps existing text behavior intact.
- Create: `tests/test_text_chat_contract.py`
  - Locks main chat, quick chat, hotkey, and no-voice boundaries.
- Create: `app/voice/__init__.py`
  - Exports the new provider-neutral Live core.
- Create: `app/voice/state.py`
  - Defines `LiveVoiceState`.
- Create: `app/voice/contracts.py`
  - Defines capture, session, and playback protocol classes.
- Create: `app/voice/fakes.py`
  - Defines fake capture, fake session, and fake playback for tests.
- Create: `app/voice/controller.py`
  - Defines `LiveConversationController`.
- Create: `tests/test_voice_core.py`
  - Covers the offline Live state machine.

This round does not create Gemini, Qt audio, TTS, or mouse-trigger runtime
modules.

---

## Phase A: Document The Clean Rebuild

**Files:**
- Modify: `docs/superpowers/specs/2026-06-22-live-rebuild-from-v1.6.2-design.md`
- Modify: `docs/superpowers/plans/2026-06-22-live-rebuild-from-v1.6.2-plan.md`

- [ ] **Step 1: Rewrite the design document**

Include these concrete decisions:

```text
Text chat:
ChatWindow / QuickChat -> TextChatController -> text provider -> text bubbles

Live:
Ctrl+Alt+V / pet voice button / later XBUTTON2
-> LiveConversationController -> AudioCapture -> GeminiLiveSession -> AudioPlayback
```

State that Gemini Live is not a TTS provider, legacy QtTextToSpeech is
manual-only, the old mouse hook is not reused, and tests never write audio
files.

- [ ] **Step 2: Rewrite this implementation plan**

Keep the plan scoped to:

```text
Phase A: docs
Phase B: text chat contract
Phase C: provider-neutral Live core with fakes
```

- [ ] **Step 3: Verify docs before commit**

Run:

```powershell
python -m pytest -q
git diff --check
```

Expected: all baseline tests pass and no whitespace errors.

- [ ] **Step 4: Stage docs only**

Run:

```powershell
git add -- docs/superpowers/specs/2026-06-22-live-rebuild-from-v1.6.2-design.md docs/superpowers/plans/2026-06-22-live-rebuild-from-v1.6.2-plan.md
git diff --cached --name-only
```

Expected staged files:

```text
docs/superpowers/plans/2026-06-22-live-rebuild-from-v1.6.2-plan.md
docs/superpowers/specs/2026-06-22-live-rebuild-from-v1.6.2-design.md
```

- [ ] **Step 5: Commit docs**

Run:

```powershell
git commit -m "Document clean voice subsystem rebuild"
```

Do not push.

---

## Phase B: Harden Text Chat Boundaries

**Files:**
- Modify: `app/controller.py`
- Create: `tests/test_text_chat_contract.py`

- [ ] **Step 1: Write failing tests for text entry routing**

Add tests with this behavior:

```python
def test_main_chat_signal_uses_single_text_entry_once(qapp, tmp_path):
    controller = build_controller(qapp, tmp_path, llm_client=RecordingClient("ok"))
    calls = []
    controller._submit_text_message = lambda text, *, source: calls.append((text, source))

    controller.chat_window.message_submitted.emit("hello")

    assert calls == [("hello", "chat_window")]
```

```python
def test_quick_chat_signal_uses_single_text_entry_once(qapp, tmp_path):
    controller = build_controller(qapp, tmp_path, llm_client=RecordingClient("ok"))
    calls = []
    controller._submit_text_message = lambda text, *, source: calls.append((text, source))

    controller.quick_chat_window.message_submitted.emit("hello")

    assert calls == [("hello", "quick_chat")]
```

- [ ] **Step 2: Write failing tests for text-only behavior**

Cover:

```python
def test_source_does_not_change_message_type(qapp, tmp_path):
    client = RecordingClient("reply")
    controller = build_controller(qapp, tmp_path, llm_client=client)

    controller.submit_user_message("from main", source="chat_window")
    wait_until(qapp, lambda: len(client.requests) == 1)
    controller.submit_user_message("from quick", source="quick_chat")
    wait_until(qapp, lambda: len(client.requests) == 2)

    assert [message.role for message in client.requests[-1]] == ["user"]
```

```python
def test_blank_text_is_not_sent(qapp, tmp_path):
    client = RecordingClient("reply")
    controller = build_controller(qapp, tmp_path, llm_client=client)

    controller.submit_user_message("   ", source="chat_window")

    assert client.requests == []
```

- [ ] **Step 3: Write failing tests for no voice side effects**

Cover:

```python
def test_text_chat_controller_has_no_voice_runtime(qapp, tmp_path):
    controller = build_controller(qapp, tmp_path, llm_client=RecordingClient("ok"))

    controller.submit_user_message("hello", source="chat_window")

    assert not hasattr(controller, "live_conversation_controller")
    assert not hasattr(controller, "speech_output_controller")
    assert not hasattr(controller, "gemini_live_session")
```

- [ ] **Step 4: Run RED tests**

Run:

```powershell
python -m pytest tests/test_text_chat_contract.py -q
```

Expected: fail because `_submit_text_message` does not exist yet.

- [ ] **Step 5: Add minimal text-only entry**

In `app/controller.py`, add:

```python
TextMessageSource = Literal["chat_window", "quick_chat"]

def _submit_text_message(self, user_text: str, *, source: TextMessageSource) -> None:
    self.submit_user_message(user_text, source=source)
```

Then route `_submit_chat_message()` and `_submit_quick_chat_message()` through
that method.

- [ ] **Step 6: Verify text contract**

Run:

```powershell
python -m pytest tests/test_text_chat_contract.py tests/test_controller.py -q
python -m pytest -q
git diff --check
```

Expected: all tests pass.

- [ ] **Step 7: Stage and commit text contract only**

Run:

```powershell
git add -- app/controller.py tests/test_text_chat_contract.py
git diff --cached --name-only
git commit -m "Harden text chat boundaries"
```

Do not push.

---

## Phase C: Add Provider-Neutral Live Core

**Files:**
- Create: `app/voice/__init__.py`
- Create: `app/voice/state.py`
- Create: `app/voice/contracts.py`
- Create: `app/voice/fakes.py`
- Create: `app/voice/controller.py`
- Create: `tests/test_voice_core.py`

- [ ] **Step 1: Write failing Live state tests**

Add tests for:

```python
def test_live_controller_defaults_to_disabled(qapp):
    controller = build_live_controller()
    assert controller.state is LiveVoiceState.DISABLED
```

```python
def test_start_moves_idle_to_starting_to_listening(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    states = []
    controller.state_changed.connect(states.append)

    controller.enable()
    controller.start()
    session.emit_connected()

    assert states == [
        LiveVoiceState.IDLE,
        LiveVoiceState.STARTING,
        LiveVoiceState.LISTENING,
    ]
    assert capture.start_calls == 1
```

- [ ] **Step 2: Write failing audio routing tests**

Cover:

```python
def test_capture_chunks_send_only_while_listening(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    capture.emit_audio(b"before")
    controller.enable()
    controller.start()
    session.emit_connected()
    capture.emit_audio(b"pcm")

    assert session.sent_audio == [b"pcm"]
```

```python
def test_empty_capture_chunk_is_ignored(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()
    capture.emit_audio(b"")

    assert session.sent_audio == []
```

- [ ] **Step 3: Write failing lifecycle tests**

Cover:

```python
def test_provider_error_releases_resources(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()

    session.fail("provider_error")

    assert controller.state is LiveVoiceState.ERROR
    assert capture.stop_calls == 1
    assert playback.stop_calls == 1
    assert session.close_calls == 1
```

```python
def test_shutdown_is_idempotent(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()

    controller.shutdown()
    controller.shutdown()

    assert session.close_calls == 1
    assert playback.close_calls == 1
```

- [ ] **Step 4: Run RED tests**

Run:

```powershell
python -m pytest tests/test_voice_core.py -q
```

Expected: fail because `app.voice` does not exist yet.

- [ ] **Step 5: Implement state and contracts**

Create `LiveVoiceState` with:

```python
DISABLED, IDLE, STARTING, LISTENING, SPEAKING, STOPPING, ERROR, CLOSED
```

Create QObject-based protocol classes for capture, session, and playback.

- [ ] **Step 6: Implement fakes**

Create fake classes that record method calls and expose helper emitters:

```python
emit_connected()
emit_audio(chunk)
fail(code)
emit_closed()
```

- [ ] **Step 7: Implement controller**

Implement only the fake-compatible lifecycle. Do not import Gemini,
QtMultimedia, QtTextToSpeech, `.env`, or mouse modules.

- [ ] **Step 8: Verify Live core**

Run:

```powershell
python -m pytest tests/test_voice_core.py tests/test_text_chat_contract.py -q
python -m pytest -q
git diff --check
```

Expected: all tests pass.

- [ ] **Step 9: Stage and commit Live core only**

Run:

```powershell
git add -- app/voice/__init__.py app/voice/state.py app/voice/contracts.py app/voice/fakes.py app/voice/controller.py tests/test_voice_core.py
git diff --cached --name-only
git commit -m "Add provider-neutral live voice core"
```

Do not push.

---

## Per-Phase Safety Checks

Before every commit, run:

```powershell
git status --short -- .env memory/chat_history.json memory/profile.json memory/ui_preferences.json assets/character/idle.png assets/character/pet requirements-skills.txt trae_skills
Get-ChildItem -Recurse -Include *.wav,*.mp3,*.pcm,*.ogg,*.m4a,*.flac -File
```

Expected:

- no protected file changes;
- no generated audio files;
- no staged `.env`, memory, asset, skill, or audio files.

## Final Acceptance For This Round

- Two documents describe a full voice subsystem rewrite.
- Text chat contract tests pass.
- Pet left-button drag regression still passes.
- Provider-neutral Live core tests pass offline.
- No Gemini, Qt audio device, QtTextToSpeech auto-reader, or mouse hook exists.
- The rebuild branch contains small commits for docs, text boundary, and Live
  core.
- Nothing is pushed.
