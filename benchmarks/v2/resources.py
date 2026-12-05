"""Process constraints and resource sampling for Benchmark v2.

The 1 GB ceiling uses a real Windows Job Object (``JOB_OBJECT_LIMIT_PROCESS_MEMORY``)
when it is available.  If the API is unavailable or refuses the assignment, the
run records that fact and falls back to an RSS watchdog; it never pretends that the
hard limit was enforced.
"""

from __future__ import annotations

import ctypes
import logging
import os
import platform
import threading
import time
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9


class _JobBasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _IoCounters(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _JobExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JobBasicLimits),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


@dataclass
class JobObjectInfo:
    requested_mb: int | None = None
    supported: bool = False
    assigned: bool = False
    verified_mb: int | None = None
    error: str | None = None
    peak_process_mb: float | None = None


class JobObject:
    """Attach the current process to a Windows Job Object with a memory ceiling."""

    def __init__(self, limit_mb: int):
        self.limit_mb = int(limit_mb)
        self.info = JobObjectInfo(requested_mb=self.limit_mb, supported=os.name == "nt")
        self.handle = None
        self._kernel32 = None

    def open(self):
        if os.name != "nt":
            self.info.error = "Job Objects are Windows-only"
            return self
        try:
            self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self._kernel32.CreateJobObjectW.restype = ctypes.c_void_p
            self._kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
            self._kernel32.SetInformationJobObject.restype = ctypes.c_int
            self._kernel32.SetInformationJobObject.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_uint32,
            ]
            self._kernel32.AssignProcessToJobObject.restype = ctypes.c_int
            self._kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            self._kernel32.QueryInformationJobObject.restype = ctypes.c_int
            self._kernel32.QueryInformationJobObject.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_uint32,
                ctypes.c_void_p,
            ]
            self._kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            self._kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            handle = self._kernel32.CreateJobObjectW(None, None)
            if not handle:
                self.info.error = f"CreateJobObjectW failed ({ctypes.get_last_error()})"
                return self
            self.handle = handle
            limits = _JobExtendedLimits()
            limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY
            limits.ProcessMemoryLimit = self.limit_mb * 1024 * 1024
            if not self._kernel32.SetInformationJobObject(
                handle,
                JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(limits),
                ctypes.sizeof(limits),
            ):
                self.info.error = f"SetInformationJobObject failed ({ctypes.get_last_error()})"
                self.close()
                return self
            process = self._kernel32.GetCurrentProcess()
            if not self._kernel32.AssignProcessToJobObject(handle, process):
                self.info.error = f"AssignProcessToJobObject failed ({ctypes.get_last_error()})"
                self.close()
                return self
            self.info.assigned = True
            self._verify()
        except (AttributeError, OSError, ValueError) as exc:
            self.info.error = f"{type(exc).__name__}: {exc}"
            self.close()
        return self

    def _verify(self):
        if not self.handle:
            return
        limits = _JobExtendedLimits()
        returned = ctypes.c_uint32()
        if not self._kernel32.QueryInformationJobObject(
            self.handle,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(limits),
            ctypes.sizeof(limits),
            ctypes.byref(returned),
        ):
            self.info.error = f"QueryInformationJobObject failed ({ctypes.get_last_error()})"
            return
        if limits.BasicLimitInformation.LimitFlags & JOB_OBJECT_LIMIT_PROCESS_MEMORY:
            self.info.verified_mb = round(limits.ProcessMemoryLimit / (1024 * 1024), 3)
        else:
            self.info.error = "memory limit flag was not retained by the job object"
        if limits.PeakProcessMemoryUsed:
            self.info.peak_process_mb = round(limits.PeakProcessMemoryUsed / (1024 * 1024), 3)

    def close(self):
        if self.handle and self._kernel32:
            try:
                self._verify()
                self._kernel32.CloseHandle(self.handle)
            except OSError as exc:
                log.debug("could not close the job object: %s", exc)
        self.handle = None


class ResourceSampler:
    """Sample process RSS/CPU and system CPU in a background thread."""

    def __init__(self, interval=0.2, rss_limit_mb=None):
        self.interval = float(interval)
        self.rss_limit_mb = rss_limit_mb
        self.samples = []
        self.watchdog_exceeded = False
        self.error = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="benchmark-resources", daemon=True)

    def start(self):
        try:
            import psutil

            self._psutil = psutil
            self._process = psutil.Process()
            self._process.cpu_percent(None)
            self._psutil.cpu_percent(None)
        except Exception as exc:  # noqa: BLE001 - sampling must never stop a run
            self.error = f"{type(exc).__name__}: {exc}"
            return self
        self.started = time.perf_counter()
        self._thread.start()
        return self

    def _run(self):
        while not self._stop.is_set():
            try:
                rss_mb = self._process.memory_info().rss / (1024 * 1024)
                cpu_percent = self._process.cpu_percent(None)
                system_percent = self._psutil.cpu_percent(None)
                self.samples.append(
                    {
                        "t": time.perf_counter() - self.started,
                        "rss_mb": rss_mb,
                        "cpu_percent": cpu_percent,
                        "system_cpu_percent": system_percent,
                    }
                )
                if self.rss_limit_mb and rss_mb > self.rss_limit_mb:
                    self.watchdog_exceeded = True
            except Exception as exc:  # noqa: BLE001 - process may be terminating
                self.error = f"{type(exc).__name__}: {exc}"
                break
            self._stop.wait(self.interval)

    def stop(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=max(1.0, self.interval * 2))

    def summary(self) -> dict:
        rss = [sample["rss_mb"] for sample in self.samples]
        cpu = [sample["cpu_percent"] for sample in self.samples]
        system = [sample["system_cpu_percent"] for sample in self.samples]
        return {
            "samples": len(self.samples),
            "peak_rss_mb": max(rss) if rss else None,
            "mean_rss_mb": sum(rss) / len(rss) if rss else None,
            "mean_cpu_percent": sum(cpu) / len(cpu) if cpu else None,
            "peak_cpu_percent": max(cpu) if cpu else None,
            "mean_system_cpu_percent": sum(system) / len(system) if system else None,
            "peak_system_cpu_percent": max(system) if system else None,
            "watchdog_exceeded": self.watchdog_exceeded,
            "error": self.error,
        }


@dataclass
class ConstraintReport:
    memory_mb: int | None = None
    cpu_core: int | None = None
    affinity_applied: list[int] | None = None
    affinity_error: str | None = None
    job: dict = field(default_factory=dict)
    fallback_rss_watchdog: bool = False
    platform: str = field(default_factory=platform.platform)
    logical_cores: int | None = None


class ResourceGuard:
    """Apply memory/CPU constraints and collect their verification report."""

    def __init__(self, memory_mb=None, cpu_core=None, interval=0.2):
        self.memory_mb = int(memory_mb) if memory_mb else None
        self.cpu_core = int(cpu_core) if cpu_core is not None else None
        self.interval = interval
        self.report = ConstraintReport(memory_mb=self.memory_mb, cpu_core=self.cpu_core)
        self.job = None
        self.sampler = None
        self._old_affinity = None

    def _apply_affinity(self):
        try:
            import psutil

            process = psutil.Process()
            old = process.cpu_affinity()
            self.report.logical_cores = psutil.cpu_count(logical=True)
            self._old_affinity = old
            if self.cpu_core is None:
                return
            wanted = self.cpu_core if self.cpu_core in old else old[0]
            process.cpu_affinity([wanted])
            self.report.affinity_applied = [wanted]
        except Exception as exc:  # noqa: BLE001 - affinity is best effort
            self.report.affinity_error = f"{type(exc).__name__}: {exc}"

    def _restore_affinity(self):
        if self._old_affinity is None:
            return
        try:
            import psutil

            psutil.Process().cpu_affinity(self._old_affinity)
        except Exception as exc:  # noqa: BLE001 - best effort on exit
            log.debug("could not restore CPU affinity: %s", exc)

    def __enter__(self):
        self._apply_affinity()
        if self.memory_mb:
            self.job = JobObject(self.memory_mb).open()
            self.report.job = self.job.info.__dict__.copy()
            self.report.fallback_rss_watchdog = not self.job.info.assigned
        self.sampler = ResourceSampler(
            self.interval,
            self.memory_mb if self.report.fallback_rss_watchdog else None,
        ).start()
        return self

    def __exit__(self, *_exc):
        if self.sampler:
            self.sampler.stop()
        if self.job:
            self.job.close()
            self.report.job = self.job.info.__dict__.copy()
        self._restore_affinity()
        return False

    def data(self) -> dict:
        result = self.report.__dict__.copy()
        result["resources"] = self.sampler.summary() if self.sampler else {}
        return result


def constraint_support() -> dict:
    """Report what this machine can actually enforce before a campaign starts."""
    info = {
        "platform": platform.platform(),
        "windows_job_objects": os.name == "nt",
        "memory_limit_mb": 1024,
        "cpu_affinity": False,
        "logical_cores": None,
        "error": None,
    }
    try:
        import psutil

        process = psutil.Process()
        info["logical_cores"] = psutil.cpu_count(logical=True)
        info["cpu_affinity"] = bool(process.cpu_affinity())
    except Exception as exc:  # noqa: BLE001 - readiness check is informational
        info["error"] = f"{type(exc).__name__}: {exc}"
    return info
