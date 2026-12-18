from __future__ import annotations
import os
import sys
import subprocess
import tempfile
import time
from typing import Tuple


def execute_python_code(code: str, timeout: int = 15) -> Tuple[str, float]:
    """
    Executes generated Python code inside an isolated temporary working directory.
    Prevents temporary SQLite/CSV artifacts from polluting the repository root
    or leaking state across turns and benchmark runs.
    """
    start_t = time.time()
    code = code.strip()

    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"

        with tempfile.TemporaryDirectory(prefix="agent_sandbox_") as sandbox_dir:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", code],
                cwd=sandbox_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding="utf-8",
                errors="replace"
            )
        exec_time = time.time() - start_t
        stdout = proc.stdout.strip()
        stderr = proc.stderr.strip()

        if proc.returncode != 0:
            output = f"BŁĄD WYKONANIA (exit code {proc.returncode}):\n{stderr or stdout}"
        elif stdout:
            output = stdout
        else:
            output = "[Kod wykonał się poprawnie, brak danych wyjściowych stdout]"

        return output, exec_time

    except subprocess.TimeoutExpired:
        exec_time = time.time() - start_t
        return f"BŁĄD: Przekroczono limit czasu ({timeout}s)!", exec_time
    except Exception as e:
        exec_time = time.time() - start_t
        return f"BŁĄD KRYTYCZNY NARZĘDZIA PYTHON: {e}", exec_time
