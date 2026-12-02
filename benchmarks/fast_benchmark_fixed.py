#!/usr/bin/env python3
"""Compatibility wrapper for the former ``fast_benchmark_fixed.py`` copy.

The implementation now lives in :mod:`benchmarks.fast_benchmark`; keeping this
module as a thin wrapper avoids two divergent copies of the same benchmark.
"""

__all__ = [
    "BenchmarkConfig",
    "BenchmarkMetrics",
    "FastBenchmark",
    "FastBenchmarkMetrics",
    "main",
]

try:
    from .fast_benchmark import (
        BenchmarkConfig,
        BenchmarkMetrics,
        FastBenchmark,
        FastBenchmarkMetrics,
        main,
    )
except ImportError:  # Executed directly as a script from the benchmarks folder.
    from fast_benchmark import (  # type: ignore[no-redef]
        BenchmarkConfig,
        BenchmarkMetrics,
        FastBenchmark,
        FastBenchmarkMetrics,
        main,
    )


if __name__ == "__main__":
    main()
