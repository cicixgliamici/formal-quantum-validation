"""Bounded subprocess measurements with explicit, conservative RSS semantics."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter


@dataclass(frozen=True)
class Measurement:
    status: str
    wall_s: float
    returncode: int | None
    peak_rss_bytes: int | None
    memory_method: str
    command: list[str]
    log: str


def gnu_time() -> str | None:
    """Only use GNU time on Linux, whose maximum-RSS unit is known to be KiB."""

    executable = Path("/usr/bin/time")
    if not sys.platform.startswith("linux") or not executable.exists():
        return None
    try:
        probe = subprocess.run([str(executable), "--version"], capture_output=True,
                               text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return str(executable) if "GNU" in probe.stdout else None


def _terminate_tree(process: subprocess.Popen) -> None:
    """Kill only the process group/tree created for this measured invocation."""

    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=10, check=False)
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def measure(command: list[str], *, cwd: Path, timeout: float, log: Path,
            memory_tool: str | None = None) -> Measurement:
    """Keep compiler logs and commands even when a phase fails or times out."""

    log.parent.mkdir(parents=True, exist_ok=True)
    rss_file = log.with_suffix(".rss")
    actual_command = command
    if memory_tool:
        actual_command = [memory_tool, "-q", "-f", "%M", "-o", str(rss_file), *command]
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    start = perf_counter()
    returncode = None
    with log.open("w", encoding="utf-8") as output:
        try:
            process = subprocess.Popen(actual_command, cwd=cwd, stdout=output,
                                       stderr=subprocess.STDOUT, **options)
            try:
                returncode = process.wait(timeout=timeout)
                status = "ok" if returncode == 0 else "error"
            except subprocess.TimeoutExpired:
                _terminate_tree(process)
                status = "timeout"
            except KeyboardInterrupt:
                _terminate_tree(process)
                raise
        except OSError as error:
            output.write(str(error))
            status = "unavailable"
    elapsed = perf_counter() - start
    peak = None
    method = "unavailable_on_this_platform"
    if memory_tool:
        method = "gnu_time_max_process_rss_not_tree_sum"
        # A killed wrapper can leave incomplete accounting; never report that as a peak.
        if status != "timeout" and rss_file.exists():
            value = rss_file.read_text(encoding="utf-8").strip()
            if value.isdecimal() and int(value) > 0:
                peak = int(value) * 1024
        if peak is None:
            method = "unavailable_or_incomplete_accounting"
    result = Measurement(status, elapsed, returncode, peak, method, actual_command, str(log))
    log.with_suffix(".process.json").write_text(json.dumps(asdict(result), indent=2), "utf-8")
    return result
