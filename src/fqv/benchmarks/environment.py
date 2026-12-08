"""Capture the actual environment and source snapshot, including uncommitted code."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
import zipfile
from pathlib import Path


def command_info(command: list[str], root: Path) -> dict:
    """Version probes are bounded setup operations, never experimental observations."""

    try:
        result = subprocess.run(command, cwd=root, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=30, check=False)
        return {"command": command, "returncode": result.returncode,
                "stdout": result.stdout, "stderr": result.stderr}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"command": command, "error": str(error)}


def source_snapshot(root: Path, output: Path) -> dict:
    """Archive source/configuration, avoiding build products and local credentials."""

    # Citation metadata belongs to the reviewed source artifact as well as its code.
    extensions = {".py", ".lean", ".v", ".sh", ".json", ".toml", ".yml", ".yaml", ".md", ".txt",
                  ".cff"}
    directories = ("src", "lean", "coq", "scripts", "tests", "integration_tests", "coq_tests",
                   ".github", "examples", "schemas", "docs")
    paths = {path for name in directories for path in (root / name).rglob("*")
             if path.is_file() and path.suffix in extensions}
    paths.update(path for path in root.iterdir() if path.is_file() and
                 (path.suffix in extensions or path.name in {"lean-toolchain", ".python-version"}))
    paths.add(root / "coq/toolchain.env")
    hashes = {}
    with zipfile.ZipFile(output / "source.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(paths):
            name = path.relative_to(root).as_posix()
            payload = path.read_bytes()
            hashes[name] = hashlib.sha256(payload).hexdigest()
            archive.writestr(name, payload)
    canonical = json.dumps(hashes, sort_keys=True).encode("utf-8")
    return {"sha256": hashlib.sha256(canonical).hexdigest(), "files": hashes,
            "archive": "source.zip"}


def _physical_memory() -> int | None:
    """Read installed RAM, not an estimate of process peak memory."""

    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        if os.name == "nt":
            import ctypes

            class MemoryStatus(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                            *[(name, ctypes.c_ulonglong) for name in
                              ("total", "available", "page_total", "page_available",
                               "virtual_total", "virtual_available", "extended")]]

            status = MemoryStatus()
            status.length = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status.total
    return None


def capture_environment(root: Path, output: Path) -> dict:
    """Use explicit nulls when the host does not expose a hardware measurement."""

    processor = platform.processor()
    cpu_info = Path("/proc/cpuinfo")
    if cpu_info.exists():
        processor = next((line.split(":", 1)[1].strip() for line in cpu_info.read_text().splitlines()
                          if line.startswith("model name")), processor)
    packages = {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()}
    clock = time.get_clock_info("perf_counter")
    (output / "python-packages.txt").write_text(
        "".join(f"{name}=={version}\n" for name, version in sorted(packages.items())), "utf-8")
    return {
        "platform": platform.platform(), "machine": platform.machine(), "processor": processor,
        "logical_cpus": os.cpu_count(), "physical_memory_bytes": _physical_memory(),
        "physical_memory_note": "host installed RAM; null means unavailable; not a process limit",
        "timer": {"implementation": clock.implementation, "resolution_s": clock.resolution,
                  "monotonic": clock.monotonic},
        "cpu_affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
        "cgroup_limits": {name: path.read_text().strip() for name in ("memory.max", "cpu.max")
                          if (path := Path("/sys/fs/cgroup") / name).is_file()},
        "python": sys.version, "python_executable": sys.executable, "packages": packages,
        "thread_environment": {key: os.environ.get(key) for key in
                               ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "git_revision": command_info(["git", "rev-parse", "HEAD"], root),
        "git_status": command_info(["git", "status", "--short"], root),
        "source_snapshot": source_snapshot(root, output),
        "pins": {name: (root / name).read_text("utf-8") for name in
                 ("lean-toolchain", "lake-manifest.json", "coq/toolchain.env")},
    }
