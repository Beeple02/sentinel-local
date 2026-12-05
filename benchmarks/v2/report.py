"""CSV, Markdown and offline HTML reports for Benchmark v2."""

from __future__ import annotations

import csv
import html
import json
import math
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from .levels import ALL_VARIANTS, LEVELS, VIDEO_STEMS

STATUS_ORDER = ("ok", "skipped", "failed", "timeout")


def _get(mapping, *keys, default=None):
    current = mapping
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _number(value):
    return value if isinstance(value, (int, float)) and math.isfinite(value) else None


def _mean(values):
    clean = [float(value) for value in values if _number(value) is not None]
    return sum(clean) / len(clean) if clean else None


def _max(values):
    clean = [float(value) for value in values if _number(value) is not None]
    return max(clean) if clean else None


def load_results(out_dir) -> list[dict]:
    results = []
    for path in sorted((Path(out_dir) / "results").glob("*.json")):
        try:
            with path.open(encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            results.append(data)
    return results


def _case_row(result: dict) -> dict:
    case = result.get("case") if isinstance(result.get("case"), dict) else {}
    timing = result.get("timing") if isinstance(result.get("timing"), dict) else {}
    detection = result.get("detection") if isinstance(result.get("detection"), dict) else {}
    tracking = result.get("tracking") if isinstance(result.get("tracking"), dict) else {}
    resources = result.get("resources") if isinstance(result.get("resources"), dict) else {}
    events = result.get("events") if isinstance(result.get("events"), dict) else {}
    by_type = events.get("by_type", {}) if isinstance(events.get("by_type"), dict) else {}
    notes = result.get("notes") or []
    if isinstance(notes, str):
        notes = [notes]
    if not notes:
        fallback = result.get("error") or result.get("reason")
        if fallback:
            notes = [fallback]
    return {
        "key": result.get("key"),
        "level": case.get("level"),
        "variant": case.get("variant"),
        "video": Path(str(case.get("video", ""))).stem,
        "rep": case.get("rep"),
        "status": result.get("status"),
        "frames": _get(result, "video", "processed_frames"),
        "wall_fps": _get(timing, "wall_fps"),
        "compute_fps": _get(timing, "compute_fps"),
        "processing_mean_ms": _get(timing, "processing_ms", "mean"),
        "processing_p95_ms": _get(timing, "processing_ms", "p95"),
        "processing_p99_ms": _get(timing, "processing_ms", "p99"),
        "detector_mean_ms": _get(timing, "detector_ms", "mean"),
        "detector_p95_ms": _get(timing, "detector_ms", "p95"),
        "precision": _get(detection, "precision"),
        "recall": _get(detection, "recall"),
        "f1": _get(detection, "f1"),
        "ap50": _get(detection, "ap50"),
        "tp": _get(detection, "tp"),
        "fp": _get(detection, "fp"),
        "fn": _get(detection, "fn"),
        "gt_count": _get(detection, "gt_count"),
        "detection_status": _get(detection, "status"),
        "tracking_status": _get(tracking, "status"),
        "mota": _get(tracking, "mota"),
        "idsw": _get(tracking, "idsw"),
        "frag": _get(tracking, "frag"),
        "idf1_approx": _get(tracking, "idf1_approx"),
        "peak_rss_mb": _get(resources, "peak_rss_mb"),
        "mean_cpu_percent": _get(resources, "mean_cpu_percent"),
        "peak_cpu_percent": _get(resources, "peak_cpu_percent"),
        "events_total": events.get("total"),
        "zone_intrusions": by_type.get("zone_intrusion", 0),
        "line_crossings": by_type.get("line_crossing", 0),
        "memory_limit_mb": _get(result, "constraints", "memory_mb"),
        "job_assigned": _get(result, "constraints", "job", "assigned"),
        "job_verified_mb": _get(result, "constraints", "job", "verified_mb"),
        "job_peak_mb": _get(result, "constraints", "job", "peak_process_mb"),
        "fallback_watchdog": _get(result, "constraints", "fallback_rss_watchdog"),
        "notes": " | ".join(str(note) for note in notes if note),
    }


def _aggregate(rows: list[dict], field: str, order=None) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[row.get(field)].append(row)
    if order:
        ordered = [name for name in order if name in groups]
        ordered.extend(sorted((name for name in groups if name not in order), key=str))
    else:
        ordered = sorted(groups, key=lambda value: str(value))
    summaries = []
    for name in ordered:
        group = groups[name]
        ok = [row for row in group if row.get("status") == "ok"]
        tracking_ok = [row for row in ok if row.get("tracking_status") == "ok"]
        tracking_statuses = {str(row.get("tracking_status") or "N/A") for row in ok}
        if tracking_ok and tracking_statuses == {"ok"}:
            tracking_status = "ok"
        elif tracking_ok:
            tracking_status = "partial"
        elif tracking_statuses == {"N/A - GT v3 required"}:
            tracking_status = "N/A - GT v3 required"
        elif tracking_statuses:
            tracking_status = ", ".join(sorted(tracking_statuses))
        else:
            tracking_status = "N/A - no completed case"
        summaries.append(
            {
                field: name,
                "cases": len(group),
                "ok": len(ok),
                "skipped": sum(row.get("status") == "skipped" for row in group),
                "failed": sum(row.get("status") in ("failed", "timeout") for row in group),
                "wall_fps_mean": _mean([row.get("wall_fps") for row in ok]),
                "compute_fps_mean": _mean([row.get("compute_fps") for row in ok]),
                "processing_p95_ms_mean": _mean([row.get("processing_p95_ms") for row in ok]),
                "detector_p95_ms_mean": _mean([row.get("detector_p95_ms") for row in ok]),
                "precision_mean": _mean([row.get("precision") for row in ok]),
                "recall_mean": _mean([row.get("recall") for row in ok]),
                "f1_mean": _mean([row.get("f1") for row in ok]),
                "ap50_mean": _mean([row.get("ap50") for row in ok]),
                "tp": sum(row.get("tp") or 0 for row in ok),
                "fp": sum(row.get("fp") or 0 for row in ok),
                "fn": sum(row.get("fn") or 0 for row in ok),
                "gt_count": sum(row.get("gt_count") or 0 for row in ok),
                "tracking_status": tracking_status,
                "mota_mean": _mean([row.get("mota") for row in tracking_ok]),
                "idsw": sum(row.get("idsw") or 0 for row in tracking_ok),
                "frag": sum(row.get("frag") or 0 for row in tracking_ok),
                "peak_rss_mb_max": _max([row.get("peak_rss_mb") for row in ok]),
                "mean_cpu_percent": _mean([row.get("mean_cpu_percent") for row in ok]),
                "peak_cpu_percent_max": _max([row.get("peak_cpu_percent") for row in ok]),
                "events_total": sum(row.get("events_total") or 0 for row in ok),
                "memory_limit_mb": _max([row.get("memory_limit_mb") for row in ok]),
                "job_assigned": any(row.get("job_assigned") for row in ok),
                "job_verified_mb": _max([row.get("job_verified_mb") for row in ok]),
                "job_peak_mb": _max([row.get("job_peak_mb") for row in ok]),
                "fallback_watchdog": any(row.get("fallback_watchdog") for row in ok),
            }
        )
    return summaries


def _video_metadata(results: list[dict]) -> dict:
    durations = {}
    for result in results:
        if result.get("status") != "ok":
            continue
        stem = Path(str(_get(result, "case", "video", default=""))).stem
        duration = _get(result, "video", "native_duration_s")
        if stem and _number(duration) is not None:
            durations[stem] = max(durations.get(stem, 0.0), float(duration))
    return durations


def calibration(results: list[dict], rows: list[dict]) -> dict:
    """Project the full campaign from measured seconds per processed frame."""
    durations = _video_metadata(results)
    case_rows = [row for row in rows if row.get("status") == "ok" and row.get("frames")]
    if not case_rows:
        return {"status": "N/A - no completed cases"}
    by_variant = defaultdict(list)
    for row in case_rows:
        by_variant[row.get("variant")].append(
            (row.get("wall_fps"), row.get("frames"), row.get("variant"))
        )
    seconds_per_frame = {}
    for variant, items in by_variant.items():
        samples = []
        for wall_fps, frames, _variant in items:
            if _number(wall_fps) and wall_fps > 0:
                samples.append(1.0 / float(wall_fps))
        if samples:
            seconds_per_frame[variant] = sum(samples) / len(samples)
    if not durations:
        return {"status": "N/A - no native video duration in results"}
    missing_videos = [stem for stem in VIDEO_STEMS if stem not in durations]
    if not seconds_per_frame:
        return {"status": "N/A - no usable throughput samples"}
    measured_variants = [name for name in ALL_VARIANTS if name in seconds_per_frame]
    missing_variants = [name for name in ALL_VARIANTS if name not in seconds_per_frame]
    average_seconds = sum(seconds_per_frame.values()) / len(seconds_per_frame)
    known_duration = sum(durations.values())
    average_duration = known_duration / len(durations)
    estimated_duration = known_duration + average_duration * len(missing_videos)
    total_sampled_frames = estimated_duration * 15.0
    cases = len(VIDEO_STEMS) * len(ALL_VARIANTS) * 3
    projected_seconds = total_sampled_frames * len(ALL_VARIANTS) * 3 * average_seconds
    load_seconds = _mean([_get(result, "detector", "load_s") for result in results])
    if load_seconds:
        projected_seconds += cases * load_seconds
    constrained_measurements = sum(1 for row in case_rows if row.get("memory_limit_mb") is not None)
    lower_bound = bool(missing_videos or missing_variants or not constrained_measurements)
    return {
        "status": "partial" if missing_videos or missing_variants else "complete",
        "seconds_per_frame_by_variant": seconds_per_frame,
        "measured_variants": measured_variants,
        "missing_variants": missing_variants,
        "average_seconds_per_frame": average_seconds,
        "known_videos": len(durations),
        "missing_videos": missing_videos,
        "estimated_duration_s": estimated_duration,
        "full_cases": cases,
        "full_projection_hours": projected_seconds / 3600.0,
        "projection_is_lower_bound": lower_bound,
        "constrained_measurements": constrained_measurements,
        "assumption": (
            "9 videos at 15 sampled fps, 11 variants, 3 repetitions; missing videos use "
            "the mean known duration, missing variants use the measured mean throughput; "
            "the projection uses unconstrained throughput, so the 1-core/1-GB full level "
            "is expected to be slower and this estimate is a lower bound"
        ),
    }


def _fmt(value, digits=2) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return "N/A"
        return f"{value:.{digits}f}"
    return str(value).replace("|", "\\|")


def _markdown_table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(_fmt(value) for value in row) + " |")
    return "\n".join(lines)


def _environment_summary(environment: dict) -> str:
    if not environment:
        return "environment.json missing"
    packages = environment.get("packages", {})
    return (
        f"{environment.get('platform', 'unknown')}; Python {environment.get('python', '?')}; "
        f"CPU cores {environment.get('cpu_count', '?')}; RAM {environment.get('memory_total_mb', '?')} MB; "
        f"torch {packages.get('torch')}; onnxruntime {packages.get('onnxruntime')}; "
        f"openvino {packages.get('openvino')}"
    )


def write_markdown(path: Path, data: dict) -> None:
    variants = data["variants"]
    levels = data["levels"]
    counts = data["counts"]
    lines = [
        "# Sentinel Benchmark v2",
        "",
        f"Generated: {data['generated_at']}",
        "",
        f"Environment: {_environment_summary(data.get('environment', {}))}",
        "",
        "## Status",
        "",
        _markdown_table(
            ["Status", "Cases"],
            [[status, counts.get(status, 0)] for status in STATUS_ORDER],
        ),
        "",
        "## Variant summary",
        "",
        _markdown_table(
            [
                "Variant",
                "Cases",
                "OK",
                "F1",
                "AP50",
                "Precision",
                "Recall",
                "Wall FPS",
                "Compute FPS",
                "p95 ms",
                "Peak RSS MB",
                "Tracking",
                "MOTA",
            ],
            [
                [
                    row["variant"],
                    row["cases"],
                    row["ok"],
                    row["f1_mean"],
                    row["ap50_mean"],
                    row["precision_mean"],
                    row["recall_mean"],
                    row["wall_fps_mean"],
                    row["compute_fps_mean"],
                    row["processing_p95_ms_mean"],
                    row["peak_rss_mb_max"],
                    row["tracking_status"],
                    row["mota_mean"],
                ]
                for row in variants
            ],
        ),
        "",
        "## Level summary",
        "",
        _markdown_table(
            ["Level", "Cases", "OK", "Failed", "Wall FPS", "F1", "p95 ms", "Peak RSS MB"],
            [
                [
                    row["level"],
                    row["cases"],
                    row["ok"],
                    row["failed"],
                    row["wall_fps_mean"],
                    row["f1_mean"],
                    row["processing_p95_ms_mean"],
                    row["peak_rss_mb_max"],
                ]
                for row in levels
            ],
        ),
        "",
        "## Per-video summary",
        "",
        _markdown_table(
            ["Video", "Cases", "OK", "Wall FPS", "F1", "AP50", "p95 ms"],
            [
                [
                    row["video"],
                    row["cases"],
                    row["ok"],
                    row["wall_fps_mean"],
                    row["f1_mean"],
                    row["ap50_mean"],
                    row["processing_p95_ms_mean"],
                ]
                for row in data["per_video"]
            ],
        ),
        "",
        "## Detection and tracking notes",
        "",
        "- Detection metrics use IoU 0.5 and top-left box coordinates after an exact 640x360 resize.",
        "- Ground truth v2 has no `track_id`, so MOTA/IDSW/Frag are `N/A - GT v3 required`.",
        "- The per-frame predictions are stored under `predictions/`; tracking metrics can be",
        "  recomputed when GT v3 arrives without rerunning inference.",
        "- Event metrics are counts only: the repository has no event-level ground truth.",
        "- Free-run levels do not sleep to a target FPS. Paced levels report deadline misses",
        "  separately from processing capacity, which is the v1 defect this suite avoids.",
        "",
        "## Constraints",
        "",
        _markdown_table(
            [
                "Variant",
                "Memory limit MB",
                "Job Object assigned",
                "Verified MB",
                "Job peak MB",
                "RSS fallback",
                "Mean CPU %",
                "Peak CPU %",
            ],
            [
                [
                    row["variant"],
                    row["memory_limit_mb"],
                    row["job_assigned"],
                    row["job_verified_mb"],
                    row["job_peak_mb"],
                    row["fallback_watchdog"],
                    row["mean_cpu_percent"],
                    row["peak_cpu_percent_max"],
                ]
                for row in variants
            ],
        ),
        "",
        "## Calibration",
        "",
    ]
    estimate = data.get("calibration", {})
    if estimate.get("status") == "N/A - no completed cases":
        lines.append("No completed case yet; run `smoke` and `fast-simple` first.")
    else:
        lines.extend(
            [
                f"Status: {estimate.get('status')}",
                "",
                _markdown_table(
                    ["Item", "Value"],
                    [
                        ["Known videos", estimate.get("known_videos")],
                        ["Missing videos", ", ".join(estimate.get("missing_videos", [])) or "none"],
                        ["Full cases (9 x 11 x 3)", estimate.get("full_cases")],
                        [
                            "Projected full campaign",
                            f"{_fmt(estimate.get('full_projection_hours'), 1)} h",
                        ],
                        [
                            "Lower bound",
                            estimate.get("projection_is_lower_bound"),
                        ],
                        [
                            "Constrained cases measured",
                            estimate.get("constrained_measurements"),
                        ],
                        ["Assumption", estimate.get("assumption")],
                    ],
                ),
                "",
            ]
        )
    lines.extend(["## Failures and skips", ""])
    problems = [row for row in data["cases"] if row.get("status") != "ok"]
    if problems:
        lines.append(
            _markdown_table(
                ["Key", "Status", "Reason"],
                [[row["key"], row["status"], row.get("notes") or ""] for row in problems],
            )
        )
    else:
        lines.append("None.")
    lines.extend(
        [
            "",
            "## Method",
            "",
            "- `src/sentinel` is unchanged: the benchmark drives the real detectors,",
            "  `World` tracker, and `RuleEngine`.",
            "- Every frame is resized exactly to 640x360, including portrait videos; GT boxes",
            "  are scaled with independent x/y factors.",
            "- The frame loop reads at the requested sample FPS (15 by default) and never adds",
            "  an artificial sleep in free-run mode.",
            "- A 1 GB memory ceiling is a real Windows Job Object on constrained levels; if the",
            "  assignment fails, the report says so and uses an RSS watchdog instead.",
            "",
            f"Raw results: `{data['out_dir']}`",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def _svg_bars(rows, key, title, unit, color="#3b82f6") -> str:
    available = [row for row in rows if _number(row.get(key)) is not None]
    if not available:
        return f"<p class='muted'>{html.escape(title)}: no data yet.</p>"
    width = 760
    row_height = 26
    label_width = 150
    top = 30
    height = top + row_height * len(available) + 10
    maximum = max(float(row[key]) for row in available) or 1.0
    bars = []
    for index, row in enumerate(available):
        value = float(row[key])
        bar_width = max(1, int((width - label_width - 90) * value / maximum))
        y = top + index * row_height
        bars.append(
            f"<text x='0' y='{y + 15}' class='label'>{html.escape(str(row.get('variant')))}</text>"
            f"<rect x='{label_width}' y='{y + 3}' width='{bar_width}' height='17' "
            f"fill='{color}' rx='3'/>"
            f"<text x='{label_width + bar_width + 6}' y='{y + 16}' class='value'>"
            f"{value:.2f} {html.escape(unit)}</text>"
        )
    return (
        f"<svg viewBox='0 0 {width} {height}' role='img' aria-label='{html.escape(title)}'>"
        f"<text x='0' y='18' class='title'>{html.escape(title)}</text>" + "".join(bars) + "</svg>"
    )


def write_html(path: Path, data: dict) -> None:
    variants = data["variants"]
    cases = data["cases"]
    cards = "".join(
        f"<div class='card'><div class='card-value'>{counts}</div>"
        f"<div class='card-label'>{html.escape(status)}</div></div>"
        for status, counts in data["counts"].items()
    )
    rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{html.escape(_fmt(value))}</td>"
            for value in (
                row["variant"],
                row["cases"],
                row["ok"],
                row["f1_mean"],
                row["ap50_mean"],
                row["wall_fps_mean"],
                row["compute_fps_mean"],
                row["processing_p95_ms_mean"],
                row["peak_rss_mb_max"],
                row["tracking_status"],
            )
        )
        + "</tr>"
        for row in variants
    )
    case_rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{html.escape(_fmt(value))}</td>"
            for value in (
                row["key"],
                row["status"],
                row["wall_fps"],
                row["f1"],
                row["processing_p95_ms"],
                row["peak_rss_mb"],
                row["notes"],
            )
        )
        + "</tr>"
        for row in cases
    )
    constraint_rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{html.escape(_fmt(value))}</td>"
            for value in (
                row["variant"],
                row["memory_limit_mb"],
                row["job_assigned"],
                row["job_verified_mb"],
                row["job_peak_mb"],
                row["fallback_watchdog"],
                row["peak_cpu_percent_max"],
                row["peak_rss_mb_max"],
            )
        )
        + "</tr>"
        for row in variants
    )
    estimate = data.get("calibration", {})
    projection = estimate.get("full_projection_hours")
    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sentinel Benchmark v2</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin: 0; padding: 28px; background: #0b1220; color: #e5e7eb;
       font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
h1, h2 {{ font-weight: 600; }}
h1 {{ margin: 0 0 4px; }}
.muted {{ color: #94a3b8; }}
.cards {{ display: flex; gap: 12px; flex-wrap: wrap; margin: 20px 0; }}
.card {{ background: #111c2f; border: 1px solid #1e293b; border-radius: 10px;
        padding: 14px 18px; min-width: 110px; }}
.card-value {{ font-size: 26px; font-weight: 700; }}
.card-label {{ color: #94a3b8; text-transform: uppercase; font-size: 11px; letter-spacing: .08em; }}
table {{ border-collapse: collapse; width: 100%; margin: 10px 0 24px; }}
th, td {{ border-bottom: 1px solid #1e293b; padding: 8px 10px; text-align: left;
          vertical-align: top; }}
th {{ color: #94a3b8; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }}
tr:hover td {{ background: #0f1a2c; }}
.panel {{ background: #111c2f; border: 1px solid #1e293b; border-radius: 12px;
          padding: 18px; margin: 16px 0 24px; }}
svg {{ width: 100%; height: auto; }}
svg .label {{ fill: #cbd5e1; font-size: 12px; }}
svg .value {{ fill: #94a3b8; font-size: 12px; }}
svg .title {{ fill: #e5e7eb; font-size: 14px; font-weight: 600; }}
code {{ background: #0f172a; padding: 2px 5px; border-radius: 4px; }}
details summary {{ cursor: pointer; color: #93c5fd; margin: 8px 0; }}
</style>
</head>
<body>
<h1>Sentinel Benchmark v2</h1>
<p class="muted">Generated {html.escape(data["generated_at"])}. Offline dashboard, no external assets.</p>
<div class="cards">{cards}</div>
<div class="panel">
<h2>Projected full campaign</h2>
<p>{_fmt(projection, 1)} h from measured throughput (calibration status: {html.escape(str(estimate.get("status", "N/A")))}).</p>
<p class="muted">{html.escape(str(estimate.get("assumption", "")))}</p>
</div>
<div class="panel"><h2>Variant summary</h2>
<table><thead><tr><th>Variant</th><th>Cases</th><th>OK</th><th>F1</th><th>AP50</th>
<th>Wall FPS</th><th>Compute FPS</th><th>p95 ms</th><th>Peak RSS MB</th><th>Tracking</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<div class="panel"><h2>Throughput</h2>{_svg_bars(variants, "wall_fps_mean", "Mean wall FPS by variant", "fps")}</div>
<div class="panel"><h2>Detection quality</h2>{_svg_bars(variants, "f1_mean", "Mean F1 by variant", "F1", "#22c55e")}</div>
<div class="panel"><h2>Latency</h2>{_svg_bars(variants, "processing_p95_ms_mean", "Mean p95 processing latency", "ms", "#f59e0b")}</div>
<div class="panel"><h2>Constraints</h2>
<table><thead><tr><th>Variant</th><th>Limit MB</th><th>Job assigned</th><th>Verified MB</th>
<th>Job peak MB</th><th>RSS fallback</th><th>Peak CPU %</th><th>Peak RSS MB</th></tr></thead>
<tbody>{constraint_rows}</tbody></table></div>
<div class="panel"><h2>Cases</h2>
<details><summary>Show every case</summary>
<table><thead><tr><th>Key</th><th>Status</th><th>Wall FPS</th><th>F1</th>
<th>p95 ms</th><th>Peak RSS MB</th><th>Notes</th></tr></thead><tbody>{case_rows}</tbody></table>
</details></div>
<p class="muted">Tracking is N/A until GT v3 with track_id is supplied. Event metrics are counts only.</p>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8", newline="\n")


def generate(out_dir) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_dir = out_dir.resolve()
    results = load_results(out_dir)
    rows = [_case_row(result) for result in results]
    counts = {status: 0 for status in STATUS_ORDER}
    for row in rows:
        counts[row.get("status") or "failed"] = counts.get(row.get("status") or "failed", 0) + 1
    summary = {
        "schema": 2,
        "generated_at": datetime.now(UTC).isoformat(),
        "out_dir": str(out_dir),
        "counts": counts,
        "environment": _read_environment(out_dir),
        "variants": _aggregate(rows, "variant", ALL_VARIANTS),
        "levels": _aggregate(rows, "level", tuple(level.name for level in LEVELS)),
        "per_video": _aggregate(rows, "video", VIDEO_STEMS),
        "cases": rows,
    }
    summary["calibration"] = calibration(results, rows)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    _write_csv(out_dir / "cases.csv", rows)
    _write_csv(out_dir / "summary.csv", summary["variants"])
    write_markdown(out_dir / "report.md", summary)
    write_html(out_dir / "dashboard.html", summary)
    return summary


def _read_environment(out_dir: Path) -> dict:
    path = out_dir / "environment.json"
    if not path.is_file():
        return {}
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8", newline="\n")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})
