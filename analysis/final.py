"""Analysis of the final measurement of one device, block by block.

Follows docs/final-measurement-plan.md: the plan's evaluation chapter, the
equivalence margin and deviations D1 to D17. Each block folder of the data
directory is analysed on its own, and the blocks that are compared against
each other (battery against mains, React Motion against Motion, left/top
against raf, the trace overhead check) are paired here explicitly.

Smoothness is judged from the frames that moved the picture on the display
(D10, metrics prefixed moved_); the probe's main-thread frame rate is reported
alongside as a supplementary metric. Equivalence follows the plan: the 90 %
Hodges-Lehmann interval inside the margin (two one-sided tests at 0.05); the
95 % interval is reported as the estimate's uncertainty.

Usage:
    .venv/bin/python analyze.py final ../data/final output/final
"""

from __future__ import annotations

import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from analyze import (ALPHA, DATASET, EQUIVALENCE_MARGIN, MIN_FRAMES_IN_WINDOW, Run, compare,
                     describe, hodges_lehmann, holm, mann_whitney, normality, present,
                     remember_environment, run_metrics, run_rows, sampling_interval, summary,
                     write_csv)

FRAME_METRICS = ("moved_refresh_ratio", "moved_over_budget_ratio", "moved_p1_fps",
                 "refresh_ratio", "over_budget_ratio", "p1_fps")
CPU_METRICS = ("main_thread_busy_ratio", "renderer_cpu_ratio", "gpu_process_cpu_ratio",
               "gpu_busy_ratio")
MAIN_TECHNIQUES = ("raf", "css-transition", "css-keyframes", "waapi", "gsap", "motion")
SWEEP_THRESHOLD = 0.9
TRACE_OVERHEAD_LIMIT = 0.02
# D17: idle GPU threshold of the supplementary VO1 sensitivity analysis, set after the data.
D17_IDLE_THRESHOLD = 0.2


@dataclass
class Measured:
    """A valid run with the facts about it the block comparisons need."""
    run: Run
    record_at: str
    traced: bool
    power: str
    low_power: object
    battery_start: object
    battery_end: object


# ---------------------------------------------------------------- loading


def load_block(folder: Path) -> tuple[list[Measured], list[dict], list[dict]]:
    """Valid runs, runs discarded here by the frame rule, and every record's conditions."""
    measured, excluded, conditions = [], [], []
    for line in (folder / "runs.ndjson").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        env = record.get("environment", {})
        power = env.get("power", {})
        conditions.append({
            "valid": bool(record.get("valid")),
            "toolVersion": record.get("toolVersion", ""),
            "browser": env.get("browser", ""),
            "display": (env.get("host", {}).get("display") or {}).get("name", ""),
            "powerStart": power.get("start", {}).get("source", ""),
            "powerEnd": power.get("end", {}).get("source", ""),
            "lowPowerStart": power.get("start", {}).get("lowPowerMode"),
            "lowPowerEnd": power.get("end", {}).get("lowPowerMode"),
            # Windows only (D19): the power mode the run started and ended in.
            "powerPlan": "|".join(sorted({(power.get(k, {}).get("powerPlan") or {}).get("mode", "")
                                          for k in ("start", "end")} - {""})),
            "sampling": sampling_interval(record),
            "renderer": env.get("renderer", ""),
            "dpr": env.get("devicePixelRatio"),
        })
        if not record.get("valid"):
            continue
        run = run_metrics(record)
        if run is None:
            continue
        one_shot = "oneShot" in record.get("meta", {})
        if not one_shot and run.frames_in_window < MIN_FRAMES_IN_WINDOW:
            excluded.append({"block": folder.name, "sequence": record.get("sequence"),
                             "scene": run.scene, "technique": run.technique,
                             "complexity": run.complexity,
                             "reason": f"{run.frames_in_window} frames in window"})
            continue
        remember_environment(record)
        measured.append(Measured(
            run=run, record_at=record.get("recordedAt", ""),
            traced=bool(record.get("traceFrames")),
            power=power.get("start", {}).get("source", ""),
            low_power=power.get("start", {}).get("lowPowerMode"),
            battery_start=power.get("start", {}).get("batteryPercent"),
            battery_end=power.get("end", {}).get("batteryPercent")))
    return measured, excluded, conditions


def block_folders(data_dir: Path) -> list[Path]:
    """Blocks of the final plan: folders with both a configuration and results."""
    return sorted(p for p in data_dir.iterdir()
                  if (p / "config.json").exists() and (p / "runs.ndjson").exists())


# ---------------------------------------------------------------- uniformity


def uniformity(data_dir: Path, blocks: dict[str, list[dict]]) -> tuple[list[dict], list[str]]:
    """Every run of every block must share tool, browser and display, and meet its block's power rules."""
    rows, problems = [], []
    for name, records in blocks.items():
        config = json.loads((data_dir / name / "config.json").read_text(encoding="utf-8"))
        batch, labels = config.get("batch", {}), config.get("labels", {})
        want_power = batch.get("requirePowerSource")
        want_low = batch.get("requireLowPowerMode")
        if want_low is None:
            want_low = labels.get("lowPowerMode") == "on"
        want_sampling = str(config.get("timing", {}).get("cpuSampleIntervalMs") or "")

        def values(key: str) -> list:
            return sorted({str(r[key]) for r in records})

        row = {"block": name, "records": len(records),
               "valid": sum(r["valid"] for r in records),
               "toolVersion": "|".join(values("toolVersion")),
               "browser": "|".join(values("browser")),
               "display": "|".join(values("display")),
               "power": "|".join(sorted({str(r["powerStart"]) for r in records}
                                        | {str(r["powerEnd"]) for r in records})),
               "lowPowerMode": "|".join(sorted({str(r["lowPowerStart"]) for r in records}
                                               | {str(r["lowPowerEnd"]) for r in records})),
               "sampling": "|".join(values("sampling")),
               "powerPlan": "|".join(v for v in values("powerPlan") if v),
               "expectedPower": want_power or "",
               "expectedLowPowerMode": str(bool(want_low)),
               "expectedSampling": want_sampling}
        for key in ("toolVersion", "browser", "display", "sampling"):
            if len(values(key)) > 1:
                problems.append(f"{name}: mixed {key} {values(key)}")
        valid = [r for r in records if r["valid"]]
        if want_power and any(r["powerStart"] != want_power or r["powerEnd"] != want_power for r in valid):
            problems.append(f"{name}: a valid run was not on {want_power} from start to end")
        if any(bool(r["lowPowerStart"]) != bool(want_low) or bool(r["lowPowerEnd"]) != bool(want_low)
               for r in valid):
            problems.append(f"{name}: low power mode not {'on' if want_low else 'off'} in every valid run")
        # D19: on battery, Windows must stay in best performance, so only the power source differs from mains.
        if want_power == "battery" and any(r["powerPlan"] not in ("", "best-performance") for r in valid):
            problems.append(f"{name}: a valid run on battery was not in the best-performance power mode")
        if any(r["sampling"] != want_sampling for r in valid):
            problems.append(f"{name}: CPU sampling differs from the configuration")
        rows.append(row)

    # Across blocks: one tool version, one browser, one display for the whole device. Patch
    # releases may differ: 0.2.1 and 0.2.2 change only how the power state is read (D16, D19).
    for key in ("toolVersion", "browser", "display"):
        seen = {r[key] for r in rows}
        if key == "toolVersion":
            seen = {".".join(v.split(".")[:2]) for v in seen}
        if len(seen) > 1:
            problems.append(f"blocks differ in {key}: {sorted(seen)}")
    return rows, problems


# Recomputed metric and the animbench summary.csv column it must match.
CROSS_CHECK = (("refresh_ratio", "refreshRatio_mean"), ("moved_refresh_ratio", "movedRefreshRatio_mean"),
               ("moved_over_budget_ratio", "movedFramesOverBudgetRatio_mean"),
               ("dropped_frames", "droppedFrames_mean"), ("display_swaps", "displaySwapCount_mean"),
               ("main_thread_busy_ratio", "mainThreadBusyRatio_mean"),
               ("renderer_cpu_ratio", "rendererCpuRatio_mean"), ("gpu_busy_ratio", "gpuBusyRatio_mean"))
CROSS_CHECK_TOLERANCE = 1e-4  # the CSV rounds to four decimals


def cross_check(folder: Path, runs: list[Run]) -> float:
    """Largest difference between this script's per-combination means and animbench's.

    Two implementations of the same formulas; a disagreement means one of them
    reads the record differently. Blocks whose summary groups runs by more than
    the combination (the trace overhead check) are skipped.
    """
    path = folder / "summary.csv"
    if not path.exists() or folder.name == "d10-trace-overhead":
        return float("nan")
    worst = 0.0
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            group = [r for r in runs if (r.technique, r.scene, str(r.complexity))
                     == (row["technique"], row["scene"], row["complexity"])]
            for ours, theirs in CROSS_CHECK:
                if not group or row.get(theirs) in (None, ""):
                    continue
                mine = float(np.mean([getattr(r, ours) for r in group]))
                if np.isfinite(mine):
                    worst = max(worst, abs(mine - float(row[theirs])))
    return worst


# ---------------------------------------------------------------- helpers


def two_groups(x: np.ndarray, y: np.ndarray, metric: str) -> dict:
    """Shift of x minus y with both intervals, the Mann-Whitney p and the equivalence verdict."""
    _, p = mann_whitney(x, y)
    shift, lo95, hi95 = hodges_lehmann(x, y, 0.95)
    _, lo90, hi90 = hodges_lehmann(x, y, 0.90)
    margin = EQUIVALENCE_MARGIN.get(metric)
    return {"metric": metric, "n_x": x.size, "n_y": y.size,
            "median_x": float(np.median(x)), "median_y": float(np.median(y)),
            "shift": shift, "ci95_low": lo95, "ci95_high": hi95, "ci90_low": lo90, "ci90_high": hi90,
            "p_raw": p, "margin": margin if margin is not None else float("nan"),
            "equivalent": margin is not None and -margin < lo90 and hi90 < margin}


def family(rows: list[dict]) -> list[dict]:
    """Holm over one family of comparisons, adding p_holm and significant."""
    for row, adjusted in zip(rows, holm([r["p_raw"] for r in rows])):
        row["p_holm"] = adjusted
        row["significant"] = adjusted < ALPHA
    return rows


def values(runs: list[Run], metric: str, **where) -> np.ndarray:
    return np.array([getattr(r, metric) for r in runs
                     if all(getattr(r, k) == v for k, v in where.items())], dtype=float)


def fmt(value, digits: int = 3) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (float, np.floating)):
        if not np.isfinite(value):
            return "–"
        return f"{value:.{digits}f}"
    return str(value)


def table(rows: list[dict], columns: list[str], digits: int = 3) -> str:
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in rows:
        lines.append("| " + " | ".join(fmt(row.get(c, ""), digits) for c in columns) + " |")
    return "\n".join(lines)


def comparison_rows(rows: list[dict], label: str) -> list[dict]:
    return [{label: r[label], "metric": r["metric"], "x": r["median_x"], "y": r["median_y"],
             "shift": r["shift"], "ci95": f"[{r['ci95_low']:+.4f}; {r['ci95_high']:+.4f}]",
             "p_holm": r["p_holm"],
             # Metrics without a margin (CPU, GPU) have no equivalence verdict.
             "equivalent": r["equivalent"] if np.isfinite(r["margin"]) else "–"} for r in rows]


# ---------------------------------------------------------------- per block


def standard_outputs(out: Path, runs: list[Run], excluded: list[dict], metrics: tuple[str, ...],
                     name: str, sampling: str) -> tuple[list[dict], list[dict]]:
    out.mkdir(parents=True, exist_ok=True)
    omnibus, pairwise = compare(runs, metrics)
    write_csv(out / "runs.csv", run_rows(runs))
    write_csv(out / "descriptive.csv", describe(runs))
    write_csv(out / "kruskal_wallis.csv", omnibus)
    write_csv(out / "mann_whitney_holm.csv", pairwise)
    write_csv(out / "shapiro.csv", normality(runs))
    write_csv(out / "excluded.csv", excluded)
    DATASET["cpuSampling"] = sampling
    (out / "summary.json").write_text(
        json.dumps(summary(Path(name), runs, omnibus, pairwise,
                           "final" if name == "main-frames" else None), indent=1), encoding="utf-8")
    return omnibus, pairwise


def median_table(runs: list[Run], metrics: tuple[str, ...]) -> list[dict]:
    rows = []
    for scene, complexity, technique in sorted({(r.scene, r.complexity, r.technique) for r in runs}):
        group = [r for r in runs if (r.scene, r.complexity, r.technique) == (scene, complexity, technique)]
        row = {"scene": scene, "complexity": complexity, "technique": technique, "n": len(group)}
        for m in metrics:
            row[m] = float(np.median([getattr(r, m) for r in group]))
        rows.append(row)
    return rows


def main_frames_section(runs: list[Run], omnibus: list[dict], pairwise: list[dict]) -> str:
    medians = median_table(runs, ("moved_refresh_ratio", "refresh_ratio", "moved_over_budget_ratio",
                                  "dropped_frames", "stale_frames", "no_update_frames"))
    kw = [o for o in omnibus if o["metric"] in ("moved_refresh_ratio", "refresh_ratio")]
    vs_raf = [p for p in pairwise if p["metric"] in ("moved_refresh_ratio", "refresh_ratio")
              and "raf" in (p["a"], p["b"])]
    rows = []
    for p in vs_raf:
        other = p["b"] if p["a"] == "raf" else p["a"]
        sign = 1 if p["b"] == "raf" else -1  # report other minus raf
        lo, hi = sorted((sign * p["ci95_low"], sign * p["ci95_high"]))
        rows.append({"scene": p["scene"], "complexity": p["complexity"], "metric": p["metric"],
                     "technique": other, "shift vs raf": sign * p["shift"],
                     "ci95": f"[{lo:+.4f}; {hi:+.4f}]", "p_holm": p["p_holm"],
                     "different": p["significant"], "equivalent": p["equivalent"]})
    return "\n\n".join([
        "## main-frames\n\nMedians per combination; display = frames that moved the picture "
        "(D10, primary), probe = main-thread frames (supplementary).",
        table(medians, ["scene", "complexity", "technique", "n", "moved_refresh_ratio", "refresh_ratio",
                        "moved_over_budget_ratio", "dropped_frames", "stale_frames", "no_update_frames"]),
        "Kruskal–Wallis per scene and complexity:",
        table(kw, ["scene", "complexity", "metric", "H", "p", "epsilon_squared"], 4),
        "Each technique against raf (Holm over the 15 pairs of the cell; different = "
        "Kruskal–Wallis and pair significant; equivalent = 90 % interval within ±0.02):",
        table(rows, ["scene", "complexity", "metric", "technique", "shift vs raf", "ci95", "p_holm",
                     "different", "equivalent"], 4),
    ])


def cpu_section(runs: list[Run], omnibus: list[dict], pairwise: list[dict], out: Path) -> str:
    metrics = ("main_thread_busy_ratio", "main_thread_script_ratio", "main_thread_style_ratio",
               "main_thread_layout_ratio", "renderer_cpu_ratio", "gpu_process_cpu_ratio",
               "gpu_busy_ratio", "gpu_idle_ratio")
    medians = median_table(runs, metrics)

    # D8: repeat the tests without runs whose idle GPU reading lies above the
    # upper Tukey fence of the block. With most idle readings at exactly 0 the
    # fence collapses to 0, so D17 adds a fixed threshold chosen after the data.
    idle = np.array([r.gpu_idle_ratio for r in runs if np.isfinite(r.gpu_idle_ratio)])
    q1, q3 = np.percentile(idle, [25, 75]) if idle.size else (np.nan, np.nan)
    fence = q3 + 1.5 * (q3 - q1)
    left_d8, changed_d8 = idle_sensitivity(runs, pairwise, fence, "d8", out)
    left_d17, changed_d17 = idle_sensitivity(runs, pairwise, D17_IDLE_THRESHOLD, "d17", out)
    zeros = int(np.sum(idle == 0))
    kw = [o for o in omnibus if o["metric"] in CPU_METRICS]
    return "\n\n".join([
        "## main-cpu (VO1)\n\nMedians per combination, shares of wall time over the "
        "steady-state window (renderer CPU can exceed 1). GPU busy is system-wide on macOS (D7).",
        table(medians, ["scene", "complexity", "technique", "n"] + list(metrics)),
        "Kruskal–Wallis per scene and complexity:",
        table(kw, ["scene", "complexity", "metric", "H", "p", "epsilon_squared"], 4),
        f"Idle GPU readings: {idle.size}, of which {zeros} are exactly 0; Q1 {q1:.3f}, Q3 {q3:.3f}, "
        f"max {idle.max() if idle.size else float('nan'):.3f}.",
        f"D8 sensitivity (pre-registered): idle GPU fence {fence:.3f} (Q3 + 1.5 IQR), {left_d8} of "
        f"{len(runs)} runs above it and left out. Pairwise conclusions that changed: {len(changed_d8)}. "
        "The fence collapses to 0 because most readings are 0, so the rule drops every run with "
        "any idle load; see D17.",
        table(changed_d8, ["scene", "complexity", "metric", "pair", "before", "after"]) if changed_d8 else "",
        f"D17 sensitivity (fixed threshold, set after the data): idle GPU above "
        f"{D17_IDLE_THRESHOLD:.2f}, {left_d17} of {len(runs)} runs left out. "
        f"Pairwise conclusions that changed: {len(changed_d17)}.",
        table(changed_d17, ["scene", "complexity", "metric", "pair", "before", "after"]) if changed_d17 else "",
    ])


def idle_sensitivity(runs: list[Run], pairwise: list[dict], threshold: float, prefix: str,
                     out: Path) -> tuple[int, list[dict]]:
    """Repeats the CPU tests without runs whose idle GPU reading exceeds the threshold."""
    kept = [r for r in runs if not (np.isfinite(r.gpu_idle_ratio) and r.gpu_idle_ratio > threshold)]
    omnibus_s, pairwise_s = compare(kept, CPU_METRICS)
    write_csv(out / f"{prefix}_kruskal_wallis.csv", omnibus_s)
    write_csv(out / f"{prefix}_mann_whitney_holm.csv", pairwise_s)
    key = lambda p: (p["scene"], p["complexity"], p["metric"], p["a"], p["b"])
    before = {key(p): p["significant"] for p in pairwise}
    changed = [{"scene": p["scene"], "complexity": p["complexity"], "metric": p["metric"],
                "pair": f"{p['a']} – {p['b']}", "before": before.get(key(p)), "after": p["significant"]}
               for p in pairwise_s if before.get(key(p)) != p["significant"]]
    write_csv(out / f"{prefix}_changed.csv", changed)
    return len(runs) - len(kept), changed


def against(runs_x: list[Run], runs_y: list[Run], metrics: tuple[str, ...], scene: str,
            label: str = "complexity") -> list[dict]:
    """x against y per complexity, Holm over the complexities of each metric."""
    rows = []
    for metric in metrics:
        if not (present(runs_x, metric) and present(runs_y, metric)):
            continue
        group = []
        for complexity in sorted({r.complexity for r in runs_x}):
            x = values(runs_x, metric, scene=scene, complexity=complexity)
            y = values(runs_y, metric, scene=scene, complexity=complexity)
            if x.size and y.size:
                group.append({label: complexity, **two_groups(x, y, metric)})
        rows.extend(family(group))
    return rows


def sweep_section(runs: list[Run]) -> tuple[str, list[dict]]:
    levels = sorted({r.complexity for r in runs})
    rows = []
    for technique in sorted({r.technique for r in runs}):
        row = {"technique": technique}
        for metric, name in (("moved_refresh_ratio", "display"), ("refresh_ratio", "probe")):
            medians = {c: float(np.median(values(runs, metric, technique=technique, complexity=c)))
                       for c in levels}
            holds = None
            for c in levels:
                if medians[c] < SWEEP_THRESHOLD:
                    break
                holds = c
            row[f"{name} threshold"] = ("≥ " if holds == levels[-1] else "") + (
                str(holds) if holds is not None else f"< {levels[0]}")
            for c in levels:
                row[f"{name} {c}"] = medians[c]
        rows.append(row)
    below_first = [r["technique"] for r in rows
                   if r[f"display {levels[0]}"] < SWEEP_THRESHOLD or r[f"probe {levels[0]}"] < SWEEP_THRESHOLD]
    text = "\n\n".join([
        f"## sweep-vo5 (VO5)\n\nThreshold = highest level up to which the median ratio stays "
        f"≥ {SWEEP_THRESHOLD} at every level. D11 rule (a technique below 0.9 at {levels[0]} "
        f"needs lower levels measured): {'triggered by ' + ', '.join(below_first) if below_first else 'not triggered'}.",
        table(rows, ["technique", "display threshold", "probe threshold"]
              + [f"display {c}" for c in levels] + [f"probe {c}" for c in levels]),
    ])
    return text, rows


def separate_section(name: str, runs: list[Run], note: str) -> str:
    metrics = ("moved_refresh_ratio", "refresh_ratio", "moved_over_budget_ratio", "moved_max_interval_ms",
               "dropped_frames", "stale_frames", "no_update_frames", "moved_frames", "display_swaps")
    return "\n\n".join([f"## {name}\n\n{note}",
                        table(median_table(runs, metrics),
                              ["scene", "complexity", "technique", "n"] + list(metrics))])


def view_transition_section(measured: list[Measured], data_dir: Path) -> tuple[str, list[dict]]:
    one_shot = {}
    for line in (data_dir / "view-transition" / "runs.ndjson").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record.get("valid"):
            c = record["combination"]
            one_shot.setdefault((c["scene"], int(c["complexity"])), []).append(record["meta"].get("oneShot", {}))
    rows = []
    runs = [m.run for m in measured]
    for (scene, complexity), shots in sorted(one_shot.items()):
        group = [r for r in runs if (r.scene, r.complexity) == (scene, complexity)]
        rows.append({
            "scene": scene, "complexity": complexity, "n": len(group),
            "prepareMs": float(np.median([s.get("prepareMs", np.nan) for s in shots])),
            "playMs": float(np.median([s.get("playMs", np.nan) for s in shots])),
            "moved_refresh_ratio": float(np.median([r.moved_refresh_ratio for r in group])),
            "refresh_ratio": float(np.median([r.refresh_ratio for r in group])),
            "moved_over_budget_ratio": float(np.median([r.moved_over_budget_ratio for r in group])),
            "over_budget_ratio": float(np.median([r.over_budget_ratio for r in group])),
            "moved_max_interval_ms": float(np.median([r.moved_max_interval_ms for r in group])),
            "max_interval_ms": float(np.median([r.max_interval_ms for r in group])),
        })
    text = "\n\n".join([
        "## view-transition\n\nOne-shot transition (duration 1000 ms); window from ready to the end "
        "of the transition, so preparation is outside the frame metrics. Medians.",
        table(rows, list(rows[0].keys()) if rows else []),
    ])
    return text, rows


def battery_sessions(loaded: dict[str, list[Measured]], low_power: bool) -> list[str]:
    """Blocks measured in sessions that together make one battery block: battery + battery-2
    on the Mac (D15), halves battery-a, battery-b and top-ups battery-c… on the Asus (D19, D21)."""
    base = "battery-lpm" if low_power else "battery"
    return sorted(name for name in loaded
                  if name == base or re.fullmatch(rf"{base}-(\d|[a-z])", name))


def battery_set(measured: list[Measured], limit: int = 10) -> list[Run]:
    """First `limit` valid runs per technique in time order (D15, D21)."""
    chosen = []
    for technique in sorted({m.run.technique for m in measured}):
        group = sorted((m for m in measured if m.run.technique == technique), key=lambda m: m.record_at)
        chosen.extend(m.run for m in group[:limit])
    return chosen


def short_of_ten(chosen: list[Run]) -> str:
    """The pooled battery set must hold 10 valid runs per technique (D15, D19)."""
    counts = {t: sum(1 for r in chosen if r.technique == t) for t in MAIN_TECHNIQUES}
    short = {t: n for t, n in counts.items() if n < 10}
    if not short:
        return "Every technique has 10 runs."
    return ("INCOMPLETE, fewer than 10 runs: "
            + ", ".join(f"{t} {n}" for t, n in short.items()) + ".")


def per_technique(x_runs: list[Run], y_runs: list[Run], metrics: tuple[str, ...]) -> list[dict]:
    rows = []
    for metric in metrics:
        group = []
        for technique in MAIN_TECHNIQUES:
            x = values(x_runs, metric, technique=technique)
            y = values(y_runs, metric, technique=technique)
            if x.size and y.size:
                group.append({"technique": technique, **two_groups(x, y, metric)})
        rows.extend(family(group))
    return rows


def power_page(mains: list[Run], battery: list[Run], lpm: list[Run],
               vs_mains: list[dict], vs_battery: list[dict]) -> list[dict]:
    """Per technique, the three power conditions and both comparisons, for the results page."""
    def verdict(rows: list[dict], technique: str, metric: str) -> dict | None:
        row = next((r for r in rows if r["technique"] == technique and r["metric"] == metric), None)
        if row is None:
            return None
        return {"shift": row["shift"], "ci95": [row["ci95_low"], row["ci95_high"]],
                "different": bool(row["significant"]), "equivalent": bool(row["equivalent"])}

    out = []
    for technique in MAIN_TECHNIQUES:
        entry = {"technique": technique}
        for name, group in (("mains", mains), ("battery", battery), ("lowPower", lpm)):
            if values(group, "refresh_ratio", technique=technique).size == 0:
                entry[name] = None  # no valid run, e.g. energy saver on the Asus (D22)
                continue
            entry[name] = {
                "display": float(np.median(values(group, "moved_refresh_ratio", technique=technique))),
                "probe": float(np.median(values(group, "refresh_ratio", technique=technique))),
                "dropped": float(np.median(values(group, "dropped_frames", technique=technique))),
                "runs": int(values(group, "refresh_ratio", technique=technique).size),
            }
        entry["batteryVsMains"] = {m: verdict(vs_mains, technique, k)
                                   for m, k in (("display", "moved_refresh_ratio"), ("probe", "refresh_ratio"))}
        entry["lowPowerVsBattery"] = {m: verdict(vs_battery, technique, k)
                                      for m, k in (("display", "moved_refresh_ratio"), ("probe", "refresh_ratio"))}
        out.append(entry)
    return out


# ---------------------------------------------------------------- main


def main(data_dir: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    loaded, conditions, excluded_all = {}, {}, []
    for folder in block_folders(data_dir):
        DATASET.clear()
        measured, excluded, records = load_block(folder)
        loaded[folder.name] = measured
        conditions[folder.name] = records
        excluded_all.extend(excluded)

    rows, problems = uniformity(data_dir, conditions)
    for row in rows:
        row["crossCheck"] = cross_check(data_dir / row["block"], [m.run for m in loaded[row["block"]]])
        if row["crossCheck"] > CROSS_CHECK_TOLERANCE:
            problems.append(f"{row['block']}: recomputed metrics differ from animbench's summary.csv "
                            f"by {row['crossCheck']:.2g}")
    write_csv(out_dir / "uniformity.csv", rows)
    write_csv(out_dir / "excluded.csv", excluded_all)
    if problems:
        print("UNIFORMITY CHECK FAILED:", *problems, sep="\n  ")
        sys.exit(1)

    runs = {name: [m.run for m in measured] for name, measured in loaded.items()}
    page: dict = {}
    counts = [{"block": name, "combination": f"{r[0]} {r[1]} {r[2]}", "valid": r[3]}
              for name, block in runs.items() if not name.startswith("battery")
              for r in [(s, c, t, sum(1 for x in block if (x.scene, x.complexity, x.technique) == (s, c, t)))
                        for s, c, t in sorted({(x.scene, x.complexity, x.technique) for x in block})]
              if r[3] < 8]
    sections = [
        "# Final measurement, analysis\n\nGenerated by `analyze.py final`. Plan: "
        "docs/final-measurement-plan.md.",
        "## Uniformity\n\nEvery block: one tool version, browser and display; power source and low "
        "power mode as the block requires. crossCheck = largest difference between the metrics "
        "recomputed here and animbench's summary.csv (rounded to 4 decimals).",
        table(rows, ["block", "records", "valid", "toolVersion", "browser", "display", "power",
                     "lowPowerMode", "sampling", "crossCheck"], 6),
        f"Runs excluded by the analysis (frame rule): {len(excluded_all)}. Combinations with fewer "
        f"than 8 valid runs: {len(counts)}" + (" – " + ", ".join(f"{c['block']} {c['combination']} ({c['valid']})"
                                                               for c in counts) if counts else "."),
    ]

    # main-frames: the main matrix, display metrics primary.
    if "main-frames" in runs:
        omnibus, pairwise = standard_outputs(out_dir / "main-frames", runs["main-frames"], [],
                                             FRAME_METRICS, "main-frames", "")
        sections.append(main_frames_section(runs["main-frames"], omnibus, pairwise))

    if "main-cpu" in runs:
        out = out_dir / "main-cpu"
        omnibus, pairwise = standard_outputs(out, runs["main-cpu"], [], CPU_METRICS, "main-cpu", "1000")
        sections.append(cpu_section(runs["main-cpu"], omnibus, pairwise, out))
        page["cpu"] = [{"scene": r["scene"], "complexity": r["complexity"], "technique": r["technique"],
                        "runs": r["n"], "rendererCpu": r["renderer_cpu_ratio"],
                        "mainThreadBusy": r["main_thread_busy_ratio"],
                        "mainThreadLayout": r["main_thread_layout_ratio"], "gpuBusy": r["gpu_busy_ratio"]}
                       for r in median_table(runs["main-cpu"], ("renderer_cpu_ratio", "main_thread_busy_ratio",
                                                                "main_thread_layout_ratio", "gpu_busy_ratio"))]

    # D9: left and top against the reference loop.
    if "left-top" in runs and "main-frames" in runs:
        raf = [r for r in runs["main-frames"] if r.technique == "raf"]
        frames = against(runs["left-top"], raf, ("moved_refresh_ratio", "refresh_ratio",
                                                  "moved_over_budget_ratio"), "grid")
        cpu = []
        if "left-top-cpu" in runs and "main-cpu" in runs:
            raf_cpu = [r for r in runs["main-cpu"] if r.technique == "raf"]
            cpu = against(runs["left-top-cpu"], raf_cpu, ("main_thread_busy_ratio", "main_thread_layout_ratio",
                                                          "renderer_cpu_ratio", "gpu_busy_ratio"), "grid")
        (out_dir / "left-top").mkdir(exist_ok=True)
        write_csv(out_dir / "left-top" / "against_raf.csv", frames + cpu)
        sections.append("## left-top against raf (D9)\n\nraf-left-top minus raf, grid; Holm over "
                        "the three complexities of each metric.\n\n"
                        + table(comparison_rows(frames + cpu, "complexity"),
                                ["complexity", "metric", "x", "y", "shift", "ci95", "p_holm", "equivalent"], 4))

    if "sweep-vo5" in runs:
        out = out_dir / "sweep-vo5"
        standard_outputs(out, runs["sweep-vo5"], [], FRAME_METRICS, "sweep-vo5", "")
        text, threshold_rows = sweep_section(runs["sweep-vo5"])
        write_csv(out / "threshold.csv", threshold_rows)
        sections.append(text)

    notes = {
        "lottie": "Separate regime, not validated against the reference; plays a document generated "
                  "from the same spec (re-measured after D14).",
        "scroll-driven": "Separate regime, parallax only; progress comes from the scroller.",
    }
    for name, note in notes.items():
        if name in runs:
            out = out_dir / name
            out.mkdir(exist_ok=True)
            write_csv(out / "runs.csv", run_rows(runs[name]))
            write_csv(out / "descriptive.csv", describe(runs[name]))
            sections.append(separate_section(name, runs[name], note))

    if "view-transition" in loaded:
        text, vt_rows = view_transition_section(loaded["view-transition"], data_dir)
        out = out_dir / "view-transition"
        out.mkdir(exist_ok=True)
        write_csv(out / "runs.csv", run_rows(runs["view-transition"]))
        write_csv(out / "one_shot.csv", vt_rows)
        sections.append(text)

    # React Motion against vanilla Motion from the main matrix.
    if "react-motion" in runs and "main-frames" in runs:
        motion = [r for r in runs["main-frames"] if r.technique == "motion"]
        rows_rm = against(runs["react-motion"], motion, ("moved_refresh_ratio", "refresh_ratio",
                                                         "moved_over_budget_ratio"), "grid")
        (out_dir / "react-motion").mkdir(exist_ok=True)
        write_csv(out_dir / "react-motion" / "against_motion.csv", rows_rm)
        sections.append("## react-motion against motion\n\nreact-motion minus vanilla motion "
                        "(main-frames), grid; Holm over the three complexities.\n\n"
                        + table(comparison_rows(rows_rm, "complexity"),
                                ["complexity", "metric", "x", "y", "shift", "ci95", "p_holm", "equivalent"], 4))

    # D5 and D15: battery (both sessions) against mains, low power mode against battery.
    # Battery sessions are pooled; their count is checked on the pooled set (10 per technique).
    battery_names = battery_sessions(loaded, low_power=False)
    if battery_names and "main-frames" in runs:
        sessions = [m for name in battery_names for m in loaded[name]]
        battery = battery_set(sessions)
        mains = [r for r in runs["main-frames"] if r.scene == "grid" and r.complexity == 2000]
        metrics = ("moved_refresh_ratio", "refresh_ratio", "moved_over_budget_ratio")
        vs_mains = per_technique(battery, mains, metrics)
        out = out_dir / "battery"
        out.mkdir(exist_ok=True)
        write_csv(out / "battery_vs_mains.csv", vs_mains)
        levels = [m.battery_start for m in sessions] + [m.battery_end for m in sessions]
        text = (f"## battery against mains (D5, D15, D21)\n\n{' + '.join(battery_names)}, first 10 valid "
                f"runs per technique by time ({len(battery)} runs, charge {min(levels)}–{max(levels)} %), "
                "minus main-frames grid 2000. Holm over the six techniques. "
                + short_of_ten(battery) + "\n\n"
                + table(comparison_rows(vs_mains, "technique"),
                        ["technique", "metric", "x", "y", "shift", "ci95", "p_holm", "equivalent"], 4))
        lpm_names = battery_sessions(loaded, low_power=True)
        if lpm_names:
            lpm_sessions = [m for name in lpm_names for m in loaded[name]]
            lpm = battery_set(lpm_sessions)
            vs_battery = per_technique(lpm, battery, metrics)
            write_csv(out / "low_power_vs_battery.csv", vs_battery)
            lpm_levels = [m.battery_start for m in lpm_sessions] + [m.battery_end for m in lpm_sessions]
            page["power"] = power_page(mains, battery, lpm, vs_mains, vs_battery)
            text += (f"\n\n## low power mode against battery (D15)\n\n{' + '.join(lpm_names)}, first 10 valid "
                     f"runs per technique by time (charge {min(lpm_levels)}–{max(lpm_levels)} %) minus the "
                     "battery set above. " + short_of_ten(lpm) + "\n\n"
                     + table(comparison_rows(vs_battery, "technique"),
                             ["technique", "metric", "x", "y", "shift", "ci95", "p_holm", "equivalent"], 4))
        sections.append(text)

    # D10: trace overhead, traced minus untraced, probe ratio.
    if "d10-trace-overhead" in loaded:
        measured = loaded["d10-trace-overhead"]
        rows_d10 = []
        for technique in sorted({m.run.technique for m in measured}):
            x = np.array([m.run.refresh_ratio for m in measured if m.run.technique == technique and m.traced])
            y = np.array([m.run.refresh_ratio for m in measured if m.run.technique == technique and not m.traced])
            row = {"technique": technique, **two_groups(x, y, "refresh_ratio")}
            row["within_limit"] = -TRACE_OVERHEAD_LIMIT < row["ci95_low"] and row["ci95_high"] < TRACE_OVERHEAD_LIMIT
            rows_d10.append(row)
        (out_dir / "d10-trace-overhead").mkdir(exist_ok=True)
        write_csv(out_dir / "d10-trace-overhead" / "overhead.csv", rows_d10)
        sections.append("## d10-trace-overhead\n\nProbe refresh ratio, traced minus untraced; rule: "
                        "95 % interval within ±0.02 for both techniques.\n\n"
                        + table([{"technique": r["technique"], "traced": r["median_x"], "untraced": r["median_y"],
                                  "shift": r["shift"], "ci95": f"[{r['ci95_low']:+.4f}; {r['ci95_high']:+.4f}]",
                                  "within ±0.02": r["within_limit"]} for r in rows_d10],
                                ["technique", "traced", "untraced", "shift", "ci95", "within ±0.02"], 4))

    # The results page imports this one file next to main-frames/summary.json.
    (out_dir / "page.json").write_text(json.dumps(page, indent=1), encoding="utf-8")
    (out_dir / "report.md").write_text("\n\n".join(s for s in sections if s) + "\n", encoding="utf-8")
    print(f"{len(runs)} blocks, {sum(len(v) for v in runs.values())} valid runs, uniformity passed")
    print(f"written to {out_dir}")
