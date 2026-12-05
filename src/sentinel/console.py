"""Console encoding helpers for Windows terminals."""

import sys


def configure_stdio():
    """Use UTF-8 for stdout/stderr when the stream supports reconfiguration."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass
