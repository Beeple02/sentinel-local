"""Small serializable health snapshot shared by headless and remote consumers."""

import os
from dataclasses import asdict, dataclass
from pathlib import Path


def process_memory_mb():
    """Return this process's resident memory in MiB using standard-library APIs."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        get_current_process = ctypes.windll.kernel32.GetCurrentProcess
        get_current_process.restype = wintypes.HANDLE
        get_memory_info = ctypes.windll.psapi.GetProcessMemoryInfo
        get_memory_info.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemoryCounters),
            wintypes.DWORD,
        ]
        get_memory_info.restype = wintypes.BOOL
        ok = get_memory_info(get_current_process(), ctypes.byref(counters), counters.cb)
        if ok:
            return counters.WorkingSetSize / (1024 * 1024)
    elif Path("/proc/self/statm").exists():
        try:
            resident_pages = int(Path("/proc/self/statm").read_text().split()[1])
            return resident_pages * os.sysconf("SC_PAGE_SIZE") / (1024 * 1024)
        except (OSError, IndexError, ValueError):
            pass

    try:
        import resource

        peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # macOS reports bytes; Linux and the BSDs report KiB.
        return peak_rss / (1024 * 1024 if os.uname().sysname == "Darwin" else 1024)
    except (ImportError, AttributeError, OSError, ValueError):
        return 0.0


@dataclass(slots=True)
class HealthSnapshot:
    timestamp: float
    fps: float
    inference_ms: float
    track_count: int
    source_ok: bool
    arduino_status: str = "SIMULATOR"
    process_memory_mb: float = 0.0
    arduino_sensor_status: str = "SIMULATOR"
    arduino_pan_deg: float | None = None
    arduino_tilt_deg: float | None = None
    compass_heading_deg: float | None = None

    def as_message(self):
        return asdict(self)
