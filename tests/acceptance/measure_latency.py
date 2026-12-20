#!/usr/bin/env python3
"""Summarize a reviewer-transcribed M1 video; this does not validate the video."""

import argparse
import csv
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import median


GROUPS = ("normal", "contrast")
FIELDS = ("run", "group", "fps", "press_frame", "stable_frame", "ghost_text_seen")
MILLISECONDS = Decimal(1000)


def analyze(path):
    groups = {group: [] for group in GROUPS}
    identities = set()
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = csv.DictReader(fh)
        if rows.fieldnames != list(FIELDS):
            raise ValueError("CSV 表头必须为：" + ",".join(FIELDS))
        for line, row in enumerate(rows, 2):
            try:
                group = row["group"]
                if group not in groups or None in row or None in row.values():
                    raise ValueError("分组或列数不正确")
                run = int(row["run"])
                fps = Decimal(row["fps"])
                press, stable = int(row["press_frame"]), int(row["stable_frame"])
                ghost = row["ghost_text_seen"]
                if run < 1 or run > 20 or (group, run) in identities:
                    raise ValueError("组内 run 应为唯一的 1 至 20")
                if not fps.is_finite() or not 1 <= fps <= 1000 or not 0 <= press < stable:
                    raise ValueError("帧率必须为 1–1000，且稳定帧必须晚于按下帧")
                if ghost not in {"yes", "no"}:
                    raise ValueError("ghost_text_seen 只能为 yes 或 no")
            except (ValueError, InvalidOperation) as exc:
                raise ValueError(f"第 {line} 行：{exc}") from exc
            identities.add((group, run))
            groups[group].append((MILLISECONDS * (stable - press) / fps, ghost))
    metrics = {}
    for group in GROUPS:
        samples = groups[group]
        if len(samples) != 20:
            raise ValueError(f"{group} 需 20 个样本，只有 {len(samples)} 个")
        times = sorted(t for t, _ in samples)
        # Nearest-rank P95 per plan: 19th ordered sample at n=20.
        metrics[group] = {
            "n": len(samples),
            "p50_ms": median(times),
            "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
            "ghost_text_count": sum(ghost == "yes" for _, ghost in samples),
        }
    met = metrics["normal"]["p95_ms"] <= 1500 and not any(
        item["ghost_text_count"] for item in metrics.values()
    )
    return {
        "evidence": "transcribed-video-rows-only",
        "must_independently_check": [
            "video source and frame timing", "stock UI restored", "hardware and build identity"
        ],
        "nearest_rank_p95": True,
        "groups": metrics,
        "meets_recorded_thresholds": met,
    }


def json_decimal(value):
    if isinstance(value, Decimal):
        return round(float(value), 3)
    raise TypeError(type(value).__name__)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("csv", type=Path)
    args = cli.parse_args()
    try:
        report = analyze(args.csv)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    print(json.dumps(report, indent=2, default=json_decimal))
    return 0 if report["meets_recorded_thresholds"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
