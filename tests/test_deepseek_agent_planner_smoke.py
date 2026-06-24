from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = PROJECT_ROOT / "scripts" / "smoke_deepseek_agent_planner.py"


def safe_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("DEEPSEEK_API_KEY", None)
    env.pop("LLM_PROVIDER", None)
    return env


def test_smoke_script_requires_explicit_confirmation():
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env=safe_env(),
    )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "confirmation flag" in combined
    assert "No module named" not in combined


def test_smoke_script_direct_path_does_not_print_request_or_key(tmp_path):
    missing_env_file = tmp_path / "missing.env"
    secret_request = "SECRET_AGENT_KEY 帮我算 18 * (35 + 7)"

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--i-understand-this-sends-text-to-deepseek",
            "--request",
            secret_request,
            "--env-file",
            str(missing_env_file),
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env=safe_env(),
    )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "request_length:" in combined
    assert "safe_error_code: deepseek_missing_api_key" in combined
    assert "SECRET_AGENT_KEY" not in combined
    assert "18 * (35 + 7)" not in combined
    assert "No module named" not in combined


def test_smoke_script_accepts_model_override_without_real_connection(tmp_path):
    missing_env_file = tmp_path / "missing.env"

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.smoke_deepseek_agent_planner",
            "--i-understand-this-sends-text-to-deepseek",
            "--request",
            "现在几点？",
            "--model",
            "manual-model",
            "--env-file",
            str(missing_env_file),
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env=safe_env(),
    )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "selected_model: manual-model" in combined
    assert "safe_error_code: deepseek_missing_api_key" in combined
