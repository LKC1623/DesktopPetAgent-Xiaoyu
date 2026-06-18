# Pet Assets Validator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a read-only command-line validator for future V1.2.2 pet animation assets.

**Architecture:** A standalone `validate_assets(root)` function parses the manifest and accumulates every detected error. It uses PySide6 `QImage` for decoding, dimensions, alpha-channel, and transparent-corner checks; a thin `main()` selects the project asset directory, prints results, and returns exit code 0 or 1.

**Tech Stack:** Python 3.10+, standard-library JSON/path handling, PySide6 QImage, pytest.

---

### Task 1: Manifest and frame validator

**Files:**
- Create: `scripts/__init__.py`
- Create: `scripts/validate_pet_assets.py`
- Create: `tests/test_validate_pet_assets.py`

- [ ] Write temporary `QImage` helpers and a valid manifest test asserting `validate_assets(root) == []`.
- [ ] Add focused tests for missing/invalid JSON, version, canvas, required animations, mismatched frame/duration counts, missing/non-PNG/undecodable/wrong-sized/no-alpha/non-transparent-corner frames.
- [ ] Run `python -m pytest tests/test_validate_pet_assets.py -q` and verify failure because the module is absent.
- [ ] Implement error accumulation without modifying any source assets.
- [ ] Re-run the focused tests and verify they pass.

### Task 2: Command-line behavior and verification

**Files:**
- Modify: `tests/test_validate_pet_assets.py`
- Modify: `README.md`

- [ ] Test that `main(root)` prints `Pet assets validation passed.` and returns 0 for valid assets.
- [ ] Test that invalid assets print every error and return 1.
- [ ] Document `python scripts/validate_pet_assets.py` and its expected pre-asset failure.
- [ ] Run `python -m pytest -q`, `python -m compileall .`, and `python scripts/validate_pet_assets.py`.
- [ ] Check Git status and confirm `memory/profile.json` and `assets/character/idle.png` remain untouched and unstaged.
