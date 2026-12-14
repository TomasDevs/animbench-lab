"""Static figures for the thesis, drawn from the output of analyze.py.

Usage:
    .venv/bin/python figures.py output/pilot
    .venv/bin/python figures.py final output/final

Writes PNG at 300 dpi and SVG into <output>/figures/, plus popisky.md with the
Czech captions in the thesis format. The final mode reads the block folders
final.py writes and adds tabulky.md, Czech tables ready for the thesis. Labels are in Czech with a decimal comma,
because the figures go straight into the thesis text.

Same encoding as the results page: the story is one technique falling away
while the rest stay on the display ceiling, so CSS transitions are drawn in the
accent and every other technique in a recessive gray.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

FOCUS = "css-transition"
REFERENCE = "raf"
SCENES = ("grid", "composite")

# Validated against a white surface with the dataviz palette checks.
ACCENT = "#2a78d6"
MUTED = "#a8a7a1"
INK = "#16161a"
INK_MUTED = "#6b6b73"
GRID = "#e6e6e9"

LABELS = {
    "raf": "requestAnimationFrame",
    "css-transition": "CSS přechody",
    "css-keyframes": "CSS klíčové snímky",
    "waapi": "Web Animations API",
    "gsap": "GSAP",
    "motion": "Motion",
    "scroll-driven": "Scroll-driven",
}
SCENE_NAMES = {"grid": "Scéna grid", "composite": "Scéna composite", "parallax": "Scéna parallax"}
BUCKET_LABELS = ["1", "2", "3", "4", "5+"]

plt.rcParams.update({
    "font.family": "Arial",
    "font.size": 9,
    "axes.edgecolor": GRID,
    "axes.labelcolor": INK_MUTED,
    "axes.titlesize": 9,
    "axes.titleweight": "bold",
    "axes.titlecolor": INK,
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "xtick.color": INK_MUTED,
    "ytick.color": INK_MUTED,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "legend.frameon": False,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    # Gridlines stay behind the marks, never across them.
    "axes.axisbelow": True,
})


def decimal_comma(digits: int) -> FuncFormatter:
    return FuncFormatter(lambda v, _: f"{v:.{digits}f}".replace(".", ","))


def percent_comma() -> FuncFormatter:
    return FuncFormatter(lambda v, _: f"{v * 100:.0f} %")


def comma(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def load(out_dir: Path) -> tuple[dict, list[dict]]:
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    with (out_dir / "runs.csv").open(encoding="utf-8") as handle:
        runs = list(csv.DictReader(handle))
    return summary, runs


def save(fig: plt.Figure, folder: Path, name: str) -> None:
    for suffix in ("png", "svg"):
        fig.savefig(folder / f"{name}.{suffix}")
    plt.close(fig)


def ratio_by_complexity(summary: dict, folder: Path) -> None:
    combos = summary["combinations"]
    fig, axes = plt.subplots(1, len(SCENES), figsize=(6.3, 2.6), sharey=True)

    for index, (ax, scene) in enumerate(zip(axes, SCENES)):
        rows = [c for c in combos if c["scene"] == scene]
        levels = sorted({c["complexity"] for c in rows})
        positions = range(len(levels))
        techniques = sorted({c["technique"] for c in rows}, key=lambda t: t == FOCUS)

        for technique in techniques:
            focus = technique == FOCUS
            values = [next(c["refreshRatio"] for c in rows
                           if c["technique"] == technique and c["complexity"] == level)
                      for level in levels]
            ax.plot(list(positions), values, color=ACCENT if focus else MUTED,
                    linewidth=2 if focus else 1.5, marker="o", markersize=4,
                    markeredgecolor="white", markeredgewidth=1, zorder=3 if focus else 2,
                    # One legend entry per series, taken from the first panel.
                    label=(LABELS[FOCUS] if focus else "Ostatní techniky") if index == 0 and (focus or technique == techniques[0]) else None)

        focus_last = next(c["refreshRatio"] for c in rows
                          if c["technique"] == FOCUS and c["complexity"] == levels[-1])
        ax.annotate(comma(focus_last), (len(levels) - 1, focus_last), xytext=(6, 0),
                    textcoords="offset points", va="center", color=INK, fontweight="bold")

        ax.set_title(SCENE_NAMES[scene])
        ax.set_xticks(list(positions), [str(level) for level in levels])
        ax.set_xlabel("Počet prvků")
        ax.set_ylim(0, 1.05)
        ax.set_xlim(-0.2, len(levels) - 0.6 + 0.4)
        ax.yaxis.set_major_formatter(decimal_comma(2))

    axes[0].set_ylabel("Podíl dosažené a dosažitelné frekvence")
    handles, labels = axes[0].get_legend_handles_labels()
    order = sorted(range(len(labels)), key=lambda i: labels[i] != LABELS[FOCUS])
    fig.legend([handles[i] for i in order], [labels[i] for i in order],
               loc="lower left", ncol=2, bbox_to_anchor=(0.06, 0.98))
    fig.tight_layout()
    save(fig, folder, "podil-frekvence-podle-slozitosti")


def run_distribution(runs: list[dict], folder: Path, complexity: int) -> None:
    fig, axes = plt.subplots(1, len(SCENES), figsize=(6.3, 2.8), sharey=True)
    for ax, scene in zip(axes, SCENES):
        rows = [r for r in runs if r["scene"] == scene and int(r["complexity"]) == complexity]
        by_technique: dict[str, list[float]] = {}
        for r in rows:
            by_technique.setdefault(r["technique"], []).append(float(r["refresh_ratio"]))
        # Worst median at the bottom, so the outlier reads first.
        techniques = sorted(by_technique, key=lambda t: float(np.median(by_technique[t])))
        data = [by_technique[t] for t in techniques]
        box = ax.boxplot(data, orientation="horizontal", widths=0.5, patch_artist=True, showfliers=False,
                         medianprops={"color": INK, "linewidth": 1.2},
                         whiskerprops={"color": INK_MUTED, "linewidth": 0.8},
                         capprops={"color": INK_MUTED, "linewidth": 0.8})
        for patch, technique in zip(box["boxes"], techniques):
            patch.set_facecolor(ACCENT if technique == FOCUS else "#ececea")
            patch.set_edgecolor(ACCENT if technique == FOCUS else MUTED)
            patch.set_alpha(0.35 if technique == FOCUS else 1)
        # Every run as a dot, so ten values are not hidden behind a box.
        for i, (values, technique) in enumerate(zip(data, techniques), start=1):
            ax.scatter(values, [i] * len(values), s=10, zorder=3,
                       color=ACCENT if technique == FOCUS else INK_MUTED, linewidths=0)
        ax.set_yticks(range(1, len(techniques) + 1), [LABELS[t] for t in techniques])
        ax.set_title(SCENE_NAMES[scene])
        ax.set_xlim(0, 1.03)
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        ax.xaxis.set_major_formatter(decimal_comma(2))
        ax.set_xlabel("Podíl dosažené a dosažitelné frekvence")
    fig.tight_layout()
    save(fig, folder, f"rozlozeni-behu-{complexity}")


def frame_length(summary: dict, folder: Path, complexity: int) -> None:
    fig, axes = plt.subplots(len(SCENES), 2, figsize=(6.3, 3.8), sharey=True, sharex=True)
    for row, scene in enumerate(SCENES):
        for col, technique in enumerate((FOCUS, REFERENCE)):
            ax = axes[row][col]
            combo = next(c for c in summary["combinations"]
                         if c["scene"] == scene and c["complexity"] == complexity and c["technique"] == technique)
            focus = technique == FOCUS
            bars = ax.bar(BUCKET_LABELS, combo["buckets"], width=0.55,
                          color=ACCENT if focus else MUTED)
            for bar, share in zip(bars, combo["buckets"]):
                if share >= 0.05:
                    ax.annotate(f"{share * 100:.0f} %", (bar.get_x() + bar.get_width() / 2, share),
                                xytext=(0, 2), textcoords="offset points", ha="center",
                                va="bottom", fontsize=8, color=INK)
            ax.set_title(f"{LABELS[technique]}, {SCENE_NAMES[scene].lower()}")
            ax.set_ylim(0, 1.15)
            ax.yaxis.set_major_formatter(percent_comma())
            ax.grid(axis="x", visible=False)
    fig.supxlabel("Délka snímku v násobcích snímkového rozpočtu", color=INK_MUTED, fontsize=9)
    fig.supylabel("Podíl snímků", color=INK_MUTED, fontsize=9)
    fig.tight_layout()
    save(fig, folder, f"delka-snimku-{complexity}")


CAPTIONS = """# Popisky grafů

Číslo grafu doplň podle pořadí v práci. Zdroj u všech: vlastní zpracování.
{pilot}
## podil-frekvence-podle-slozitosti

Graf N: Podíl dosažené a dosažitelné snímkové frekvence podle počtu prvků (medián
deseti běhů). Zdroj: vlastní zpracování

## rozlozeni-behu-{top}

Graf N: Rozložení podílu dosažené a dosažitelné frekvence v jednotlivých bězích
při {top} prvcích. Zdroj: vlastní zpracování

## delka-snimku-{top}

Graf N: Rozložení délky snímků v násobcích snímkového rozpočtu při {top} prvcích.
Zdroj: vlastní zpracování
"""


# ---------------------------------------------------------------- final data

ORDER = ("raf", "css-transition", "css-keyframes", "waapi", "gsap", "motion")
SWEEP = ("raf", "css-transition", "css-keyframes", "waapi")
MARGIN = 0.02


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def num(value: str) -> float:
    return float(value) if value not in ("", "nan") else float("nan")


def cz(value: float, digits: int = 3) -> str:
    """Czech decimal comma, without a negative zero."""
    if not np.isfinite(value):
        return "–"
    text = f"{value:.{digits}f}"
    if float(text) == 0:
        text = f"{0:.{digits}f}"
    return text.replace(".", ",").replace("-", "−")


def signed(value: float, digits: int = 3) -> str:
    text = cz(value, digits)
    return text if text.startswith("−") or float(f"{value:.{digits}f}") == 0 else f"+{text}"


def interval(low: float, high: float, digits: int = 3) -> str:
    return f"[{signed(low, digits)}; {signed(high, digits)}]"


def medians(rows: list[dict], keys: tuple[str, ...], metric: str) -> dict[tuple, float]:
    groups: dict[tuple, list[float]] = {}
    for r in rows:
        value = num(r[metric])
        if np.isfinite(value):
            groups.setdefault(tuple(r[k] for k in keys), []).append(value)
    return {k: float(np.median(v)) for k, v in groups.items()}


def save_stable(fig: plt.Figure, folder: Path, name: str) -> None:
    """Like save(), but without the timestamp, so a rerun leaves the files unchanged."""
    fig.savefig(folder / f"{name}.png", metadata={"Software": None})
    fig.savefig(folder / f"{name}.svg", metadata={"Date": None})
    plt.close(fig)


def series(ax, xs, ys, focus: bool, label: str | None = None) -> None:
    ax.plot(xs, ys, color=ACCENT if focus else MUTED, linewidth=2 if focus else 1.5,
            marker="o", markersize=4, markeredgecolor="white", markeredgewidth=1,
            zorder=3 if focus else 2, label=label)


def ratio_axes(ax) -> None:
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(decimal_comma(2))


def figure_display_and_probe(summary: dict, folder: Path) -> None:
    combos = summary["combinations"]
    fig, axes = plt.subplots(2, len(SCENES), figsize=(6.3, 4.6), sharey=True, sharex=True)
    rows_meta = (("movedRefreshRatio", "Snímky na displeji"), ("refreshRatio", "Snímky hlavního vlákna"))
    for row, (metric, title) in enumerate(rows_meta):
        for col, scene in enumerate(SCENES):
            ax = axes[row][col]
            rows = [c for c in combos if c["scene"] == scene]
            levels = sorted({c["complexity"] for c in rows})
            xs = list(range(len(levels)))
            for technique in sorted(ORDER, key=lambda t: t == FOCUS):
                focus = technique == FOCUS
                ys = [next(c[metric] for c in rows if c["technique"] == technique and c["complexity"] == lv)
                      for lv in levels]
                first = row == 0 and col == 0
                label = (LABELS[FOCUS] if focus else "Ostatní techniky") if first and (focus or technique == "raf") else None
                series(ax, xs, ys, focus, label)
            last = next(c[metric] for c in rows if c["technique"] == FOCUS and c["complexity"] == levels[-1])
            ax.annotate(comma(last), (xs[-1], last), xytext=(6, -2 if last > 0.95 else 0),
                        textcoords="offset points", va="top" if last > 0.95 else "center",
                        color=INK, fontweight="bold")
            ax.set_title(f"{title}, {SCENE_NAMES[scene].lower()}")
            ax.set_xticks(xs, [str(lv) for lv in levels])
            ax.set_xlim(-0.2, len(levels) - 0.6 + 0.45)
            ratio_axes(ax)
            if row == 1:
                ax.set_xlabel("Počet prvků")
    fig.supylabel("Podíl dosažené a dosažitelné frekvence", color=INK_MUTED, fontsize=9)
    handles, labels = axes[0][0].get_legend_handles_labels()
    order = sorted(range(len(labels)), key=lambda i: labels[i] != LABELS[FOCUS])
    fig.legend([handles[i] for i in order], [labels[i] for i in order],
               loc="lower left", ncol=2, bbox_to_anchor=(0.06, 0.985))
    fig.tight_layout()
    save_stable(fig, folder, "displej-a-hlavni-vlakno")


def strip(ax, values: dict[str, list[float]], xlabel: str, digits: int, label_x: float) -> None:
    techniques = sorted(values, key=lambda t: float(np.median(values[t])))
    for i, technique in enumerate(techniques, start=1):
        focus = technique == FOCUS
        data = values[technique]
        ax.scatter(data, [i] * len(data), s=12, color=ACCENT if focus else INK_MUTED,
                   alpha=0.55, linewidths=0, zorder=3)
        median = float(np.median(data))
        ax.plot([median, median], [i - 0.28, i + 0.28], color=ACCENT if focus else INK, linewidth=2, zorder=4)
        # Medians in one column at the right edge, clear of any outlying run.
        ax.annotate(comma(median, digits), (label_x, i), ha="right", va="center", fontsize=8,
                    color=INK, fontweight="bold" if focus else "normal")
    ax.set_yticks(range(1, len(techniques) + 1), [LABELS[t] for t in techniques])
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.set_xlabel(xlabel)
    ax.xaxis.set_major_formatter(decimal_comma(1 if digits <= 2 else 2))


def figure_cpu(cpu_runs: list[dict], folder: Path, complexity: int) -> None:
    fig, axes = plt.subplots(1, len(SCENES), figsize=(6.3, 2.7))
    for ax, scene in zip(axes, SCENES):
        values: dict[str, list[float]] = {}
        for r in cpu_runs:
            if r["scene"] == scene and int(r["complexity"]) == complexity:
                values.setdefault(r["technique"], []).append(num(r["renderer_cpu_ratio"]))
        strip(ax, values, "CPU vykreslovacího procesu (jádra)", 2, 2.25)
        ax.set_xlim(0, 2.3)
        ax.set_xticks([0, 0.5, 1, 1.5, 2])
        ax.set_title(SCENE_NAMES[scene])
    fig.tight_layout()
    save_stable(fig, folder, f"vytizeni-cpu-{complexity}")


def figure_sweep(sweep_runs: list[dict], folder: Path) -> None:
    levels = sorted({int(r["complexity"]) for r in sweep_runs})
    xs = list(range(len(levels)))
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.7), sharey=True)
    for ax, (metric, title) in zip(axes, (("moved_refresh_ratio", "Snímky na displeji"),
                                          ("refresh_ratio", "Snímky hlavního vlákna"))):
        med = medians(sweep_runs, ("technique", "complexity"), metric)
        for technique in sorted(SWEEP, key=lambda t: t == FOCUS):
            focus = technique == FOCUS
            ys = [med[(technique, str(lv))] for lv in levels]
            label = (LABELS[FOCUS] if focus else "Ostatní techniky") if ax is axes[0] and (focus or technique == "raf") else None
            series(ax, xs, ys, focus, label)
        last = med[(FOCUS, str(levels[-1]))]
        ax.annotate(comma(last), (xs[-1], last), xytext=(6, -2 if last > 0.95 else 0), textcoords="offset points",
                    va="top" if last > 0.95 else "center", color=INK, fontweight="bold")
        ax.axhline(0.9, color=INK_MUTED, linewidth=0.8, linestyle=(0, (3, 3)), zorder=1)
        ax.set_title(title)
        ax.set_xticks(xs, [str(lv) for lv in levels], fontsize=7.5)
        ax.set_xlim(-0.3, len(levels) - 0.4)
        ax.set_xlabel("Počet prvků")
        ratio_axes(ax)
    axes[0].annotate("práh 0,9", (0, 0.9), xytext=(0, -9), textcoords="offset points",
                     fontsize=7.5, color=INK_MUTED)
    axes[0].set_ylabel("Podíl dosažené a dosažitelné frekvence")
    handles, labels = axes[0].get_legend_handles_labels()
    order = sorted(range(len(labels)), key=lambda i: labels[i] != LABELS[FOCUS])
    fig.legend([handles[i] for i in order], [labels[i] for i in order],
               loc="lower left", ncol=2, bbox_to_anchor=(0.06, 0.98))
    fig.tight_layout()
    save_stable(fig, folder, "prah-poctu-prvku")


def figure_low_power(lpm: list[dict], folder: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.7), sharey=True)
    by = {(r["technique"], r["metric"]): r for r in lpm}
    # Order by the display share under low power mode, worst at the bottom.
    techniques = sorted(ORDER, key=lambda t: num(by[(t, "moved_refresh_ratio")]["median_x"]))
    ys = range(1, len(techniques) + 1)
    for ax, (metric, title) in zip(axes, (("moved_refresh_ratio", "Snímky na displeji"),
                                          ("refresh_ratio", "Snímky hlavního vlákna"))):
        for y, technique in zip(ys, techniques):
            row = by[(technique, metric)]
            before, after = num(row["median_y"]), num(row["median_x"])
            ax.plot([before, after], [y, y], color=GRID, linewidth=2.5, zorder=1, solid_capstyle="round")
            ax.scatter([before], [y], s=28, color="white", edgecolors=INK_MUTED, linewidths=1.2, zorder=3,
                       label="Baterie" if y == 1 and ax is axes[0] else None)
            ax.scatter([after], [y], s=28, color=ACCENT, edgecolors="white", linewidths=0.8, zorder=4,
                       label="Baterie a úsporný režim" if y == 1 and ax is axes[0] else None)
            ax.annotate(comma(after), (after, y), xytext=(-6, 0), textcoords="offset points",
                        ha="right", va="center", fontsize=7.5, color=INK)
        ax.set_yticks(list(ys), [LABELS[t] for t in techniques])
        ax.set_xlim(0, 1.05)
        ax.xaxis.set_major_formatter(decimal_comma(2))
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        ax.set_title(title)
        ax.set_xlabel("Podíl dosažené a dosažitelné frekvence")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower left", ncol=2, bbox_to_anchor=(0.2, 0.98))
    fig.tight_layout()
    save_stable(fig, folder, "usporny-rezim")


def figure_battery_mains(mains: list[dict], folder: Path, name: str) -> None:
    """Display and main-thread share per technique on mains and on battery, one device."""
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.7), sharey=True)
    by = {(r["technique"], r["metric"]): r for r in mains}
    # Order by the display share on battery, worst at the bottom.
    techniques = sorted(ORDER, key=lambda t: num(by[(t, "moved_refresh_ratio")]["median_x"]))
    ys = range(1, len(techniques) + 1)
    for ax, (metric, title) in zip(axes, (("moved_refresh_ratio", "Snímky na displeji"),
                                          ("refresh_ratio", "Snímky hlavního vlákna"))):
        for y, technique in zip(ys, techniques):
            row = by[(technique, metric)]
            before, after = num(row["median_y"]), num(row["median_x"])
            ax.plot([before, after], [y, y], color=GRID, linewidth=2.5, zorder=1, solid_capstyle="round")
            ax.scatter([before], [y], s=28, color="white", edgecolors=INK_MUTED, linewidths=1.2, zorder=3,
                       label="Síť" if y == 1 and ax is axes[0] else None)
            ax.scatter([after], [y], s=28, color=ACCENT, edgecolors="white", linewidths=0.8, zorder=4,
                       label="Baterie" if y == 1 and ax is axes[0] else None)
            ax.annotate(comma(after), (after, y), xytext=(-6, 0), textcoords="offset points",
                        ha="right", va="center", fontsize=7.5, color=INK)
        ax.set_yticks(list(ys), [LABELS[t] for t in techniques])
        ax.set_xlim(0, 1.05)
        ax.xaxis.set_major_formatter(decimal_comma(2))
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        ax.set_title(title)
        ax.set_xlabel("Podíl dosažené a dosažitelné frekvence")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower left", ncol=2, bbox_to_anchor=(0.2, 0.98))
    fig.tight_layout()
    save_stable(fig, folder, name)


def figure_left_top(against: list[dict], folder: Path) -> None:
    by = {(r["complexity"], r["metric"]): r for r in against}
    levels = sorted({int(r["complexity"]) for r in against})
    fig, ax = plt.subplots(figsize=(4.2, 2.7))
    width = 0.34
    for i, level in enumerate(levels):
        busy = by[(str(level), "main_thread_busy_ratio")]
        layout = by[(str(level), "main_thread_layout_ratio")]
        raf_busy, lt_busy, lt_layout = num(busy["median_y"]), num(busy["median_x"]), num(layout["median_x"])
        first = i == 0
        ax.bar(i - width / 2 - 0.02, raf_busy, width, color=MUTED, label="Ostatní práce hlavního vlákna" if first else None)
        ax.bar(i + width / 2 + 0.02, lt_busy - lt_layout, width, color=MUTED)
        ax.bar(i + width / 2 + 0.02, lt_layout, width, bottom=lt_busy - lt_layout, color=ACCENT,
               label="Layout" if first else None)
        for x, value in ((i - width / 2 - 0.02, raf_busy), (i + width / 2 + 0.02, lt_busy)):
            ax.annotate(f"{value * 100:.0f} %", (x, value), xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=7.5, color=INK)
        ax.annotate(f"{level} prvků", (i, 0), xytext=(0, -16), textcoords="offset points",
                    ha="center", va="top", fontsize=9, color=INK)
    positions = [i + d for i in range(len(levels)) for d in (-width / 2 - 0.02, width / 2 + 0.02)]
    ax.set_xticks(positions, ["raf", "left/top"] * len(levels), fontsize=7.5)
    ax.set_ylabel("Podíl času hlavního vlákna")
    ax.set_ylim(0, 0.75)
    ax.yaxis.set_major_formatter(percent_comma())
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left")
    fig.tight_layout()
    save_stable(fig, folder, "left-top-hlavni-vlakno")


# ---------------------------------------------------------------- tables

def md_table(header: list[str], rows: list[list[str]], numeric_from: int = 1) -> str:
    # Numbers right-aligned; text columns (names, metric, verdict) left.
    align = ["---" if i < numeric_from or h.startswith("Závěr") else "---:" for i, h in enumerate(header)]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(align) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def verdict(significant: bool, equivalent: bool) -> str:
    if significant and equivalent:
        return "liší se, rovnocenná"
    if significant:
        return "liší se"
    if equivalent:
        return "rovnocenná"
    return "nerozhodnuto"


def table_main(summary: dict, pairwise: list[dict], complexity: int) -> str:
    out = []
    for scene in SCENES:
        rows = []
        combos = {c["technique"]: c for c in summary["combinations"]
                  if c["scene"] == scene and c["complexity"] == complexity}
        for technique in sorted(ORDER, key=lambda t: (-combos[t]["movedRefreshRatio"], ORDER.index(t))):
            c = combos[technique]
            if technique == REFERENCE:
                shift, verdict_text = "–", "reference"
            else:
                p = next(p for p in pairwise if p["scene"] == scene and int(p["complexity"]) == complexity
                         and p["metric"] == "moved_refresh_ratio" and {p["a"], p["b"]} == {technique, REFERENCE})
                sign = 1 if p["b"] == REFERENCE else -1
                lo, hi = sorted((sign * num(p["ci95_low"]), sign * num(p["ci95_high"])))
                shift = f"{signed(sign * num(p['shift']))} {interval(lo, hi)}"
                verdict_text = verdict(p["significant"] == "True", p["equivalent"] == "True")
            rows.append([LABELS[technique], cz(c["movedRefreshRatio"]), cz(c["refreshRatio"]),
                         cz(c["droppedFrames"], 0), shift, verdict_text])
        out.append(f"**{SCENE_NAMES[scene]}, {complexity} prvků**\n\n" + md_table(
            ["Technika", "Displej", "Hlavní vlákno", "Zahozené snímky", "Posun proti raf (displej) [95% IS]", "Závěr proti raf"],
            rows))
    return "\n\n".join(out)


def table_cpu(cpu_runs: list[dict], complexity: int) -> str:
    metrics = ("renderer_cpu_ratio", "main_thread_busy_ratio", "main_thread_layout_ratio",
               "gpu_process_cpu_ratio", "gpu_busy_ratio")
    med = {m: medians(cpu_runs, ("scene", "complexity", "technique"), m) for m in metrics}
    out = []
    for scene in SCENES:
        rows = []
        key = lambda t: (scene, str(complexity), t)
        for technique in sorted(ORDER, key=lambda t: med["renderer_cpu_ratio"][key(t)]):
            k = key(technique)
            rows.append([LABELS[technique], cz(med["renderer_cpu_ratio"][k], 2),
                         cz(med["main_thread_busy_ratio"][k] * 100, 1) + " %",
                         cz(med["main_thread_layout_ratio"][k] * 100, 1) + " %",
                         cz(med["gpu_process_cpu_ratio"][k], 2), cz(med["gpu_busy_ratio"][k] * 100, 0) + " %"])
        out.append(f"**{SCENE_NAMES[scene]}, {complexity} prvků**\n\n" + md_table(
            ["Technika", "CPU vykreslovacího procesu (jádra)", "Hlavní vlákno vytížené", "z toho layout",
             "CPU procesu GPU (jádra)", "Grafická karta vytížená"], rows))
    return "\n\n".join(out)


def table_sweep(threshold: list[dict], sweep_runs: list[dict]) -> str:
    probe = medians(sweep_runs, ("technique", "complexity"), "refresh_ratio")
    display = medians(sweep_runs, ("technique", "complexity"), "moved_refresh_ratio")
    top = str(max(int(r["complexity"]) for r in sweep_runs))
    rows = []
    for r in sorted(threshold, key=lambda r: ORDER.index(r["technique"])):
        t = r["technique"]
        rows.append([LABELS[t], r["display threshold"].replace("≥ ", "≥ "), cz(display[(t, top)]),
                     r["probe threshold"], cz(probe[(t, top)])])
    return md_table(["Technika", "Práh, displej", f"Displej při {top}", "Práh, hlavní vlákno",
                     f"Hlavní vlákno při {top}"], rows)


def table_pair(rows_in: list[dict], name_x: str, name_y: str) -> str:
    rows = []
    for technique in ORDER:
        for metric, metric_name in (("moved_refresh_ratio", "displej"), ("refresh_ratio", "hlavní vlákno")):
            r = next(r for r in rows_in if r["technique"] == technique and r["metric"] == metric)
            rows.append([LABELS[technique], metric_name, cz(num(r["median_y"])), cz(num(r["median_x"])),
                         f"{signed(num(r['shift']))} {interval(num(r['ci95_low']), num(r['ci95_high']))}",
                         f"[{signed(num(r['ci90_low']))}; {signed(num(r['ci90_high']))}]",
                         verdict(r["significant"] == "True", r["equivalent"] == "True")])
    return md_table(["Technika", "Metrika", name_y, name_x, "Posun [95% IS]", "90% IS", "Závěr"], rows, 2)


def table_sensitivity(cpu_runs: list[dict], d8_changed: int, d17_changed: int) -> str:
    idle = np.array([num(r["gpu_idle_ratio"]) for r in cpu_runs])
    idle = idle[np.isfinite(idle)]
    q1, q3 = np.percentile(idle, [25, 75])
    fence = q3 + 1.5 * (q3 - q1)
    rows = [
        ["D8, předem stanovené", f"Q3 + 1,5 × IQR = {cz(fence, 2)}", str(int(np.sum(idle > fence))), str(d8_changed)],
        ["D17, doplňkové (po pohledu na data)", "pevná hranice 0,20", str(int(np.sum(idle > 0.2))), str(d17_changed)],
    ]
    note = (f"Klidových hodnot {idle.size}, z toho {int(np.sum(idle == 0))} přesně 0; nenulové leží "
            f"mezi {cz(idle[idle > 0].min(), 2)} a {cz(idle[(idle > 0) & (idle < 0.2)].max(), 2)} "
            f"nebo mezi {cz(idle[idle >= 0.2].min(), 2)} a {cz(idle.max(), 2)}.")
    return md_table(["Pravidlo", "Hranice klidového vytížení GPU", "Vyřazeno běhů", "Změněné závěry dvojic"],
                    rows) + "\n\n" + note


def table_separate(final_dir: Path) -> str:
    out = []
    lottie = read_csv(final_dir / "lottie" / "runs.csv")
    rows = []
    for scene in SCENES:
        for level in sorted({int(r["complexity"]) for r in lottie}):
            group = [r for r in lottie if r["scene"] == scene and int(r["complexity"]) == level]
            rows.append([SCENE_NAMES[scene].replace("Scéna ", ""), str(level), str(len(group)),
                         cz(float(np.median([num(r["moved_refresh_ratio"]) for r in group]))),
                         cz(float(np.median([num(r["refresh_ratio"]) for r in group]))),
                         cz(float(np.median([num(r["dropped_frames"]) for r in group])), 0)])
    out.append("**Lottie**\n\n" + md_table(["Scéna", "Prvků", "Běhů", "Displej", "Hlavní vlákno", "Zahozené snímky"], rows, 2))

    vt = read_csv(final_dir / "view-transition" / "one_shot.csv")
    rows = [[r["scene"], r["complexity"], r["n"], cz(num(r["prepareMs"]), 0), cz(num(r["playMs"]), 0),
             cz(num(r["moved_refresh_ratio"])), cz(num(r["refresh_ratio"]))]
            for r in sorted(vt, key=lambda r: (SCENES.index(r["scene"]), int(r["complexity"])))]
    out.append("**View Transitions API** (jednorázový přechod, `duration=1000`)\n\n" + md_table(
        ["Scéna", "Prvků", "Běhů", "Příprava (ms)", "Přehrání (ms)", "Displej", "Hlavní vlákno"], rows, 2))

    sd = read_csv(final_dir / "scroll-driven" / "runs.csv")
    rows = []
    for level in sorted({int(r["complexity"]) for r in sd}):
        group = [r for r in sd if int(r["complexity"]) == level]
        rows.append([str(level), str(len(group)),
                     cz(float(np.median([num(r["moved_refresh_ratio"]) for r in group]))),
                     cz(float(np.median([num(r["refresh_ratio"]) for r in group]))),
                     cz(float(np.median([num(r["dropped_frames"]) for r in group])), 0)])
    out.append("**Scroll-driven, scéna parallax**\n\n" + md_table(
        ["Prvků", "Běhů", "Displej", "Hlavní vlákno", "Zahozené snímky"], rows, 1))

    rm = read_csv(final_dir / "react-motion" / "against_motion.csv")
    rows = []
    for r in sorted(rm, key=lambda r: int(r["complexity"])):
        if r["metric"] not in ("moved_refresh_ratio", "refresh_ratio"):
            continue
        rows.append([r["complexity"], "displej" if r["metric"] == "moved_refresh_ratio" else "hlavní vlákno",
                     cz(num(r["median_x"])), cz(num(r["median_y"])),
                     f"{signed(num(r['shift']))} {interval(num(r['ci95_low']), num(r['ci95_high']))}",
                     verdict(r["significant"] == "True", r["equivalent"] == "True")])
    out.append("**React Motion proti Motion (vanilla), scéna grid**\n\n" + md_table(
        ["Prvků", "Metrika", "React Motion", "Motion", "Posun [95% IS]", "Závěr"], rows, 2))
    return "\n\n".join(out)


def table_left_top(against: list[dict]) -> str:
    names = {"moved_refresh_ratio": "displej", "refresh_ratio": "hlavní vlákno",
             "main_thread_busy_ratio": "hlavní vlákno vytížené", "main_thread_layout_ratio": "layout",
             "renderer_cpu_ratio": "CPU vykreslovacího procesu (jádra)"}
    rows = []
    for r in sorted(against, key=lambda r: (list(names).index(r["metric"]) if r["metric"] in names else 99,
                                            int(r["complexity"]))):
        if r["metric"] not in names:
            continue
        rows.append([names[r["metric"]], r["complexity"], cz(num(r["median_y"])), cz(num(r["median_x"])),
                     f"{signed(num(r['shift']))} {interval(num(r['ci95_low']), num(r['ci95_high']))}"])
    return md_table(["Metrika", "Prvků", "raf", "left/top", "Posun [95% IS]"], rows, 2)


TABLES_HEAD = """# Tabulky pro text práce

Vygenerováno skriptem analysis/figures.py z výstupu analysis/final.py
(závěrečné měření, MacBook Air M3, vestavěný displej 60 Hz). Medián deseti
platných běhů na kombinaci. Displej = podíl obnovení, ve kterých se obraz
pohnul (záznam kompozitoru, hlavní metrika podle D10); hlavní vlákno = podíl
snímků v hlavním vlákně stránky (doplňková metrika). Závěr: „liší se“ =
Kruskalův–Wallisův test i dvojice po Holmově korekci p < 0,05; „rovnocenná“ =
90% interval Hodgesova–Lehmannova posunu leží v mezích ±0,02. IS = interval
spolehlivosti.
"""


def final_main(out_dir: Path) -> None:
    folder = out_dir / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    plt.rcParams["svg.hashsalt"] = "animbench-lab"

    summary = json.loads((out_dir / "main-frames" / "summary.json").read_text(encoding="utf-8"))
    pairwise = read_csv(out_dir / "main-frames" / "mann_whitney_holm.csv")
    cpu_runs = read_csv(out_dir / "main-cpu" / "runs.csv")
    sweep_runs = read_csv(out_dir / "sweep-vo5" / "runs.csv")
    threshold = read_csv(out_dir / "sweep-vo5" / "threshold.csv")
    lpm = read_csv(out_dir / "battery" / "low_power_vs_battery.csv")
    mains = read_csv(out_dir / "battery" / "battery_vs_mains.csv")
    left_top = read_csv(out_dir / "left-top" / "against_raf.csv")
    top = max(c["complexity"] for c in summary["combinations"])

    figure_display_and_probe(summary, folder)
    figure_cpu(cpu_runs, folder, top)
    figure_sweep(sweep_runs, folder)
    figure_low_power(lpm, folder)
    figure_left_top(left_top, folder)

    d8 = len(read_csv(out_dir / "main-cpu" / "d8_changed.csv"))
    d17 = len(read_csv(out_dir / "main-cpu" / "d17_changed.csv"))
    sections = [
        TABLES_HEAD,
        f"## Hlavní matice při {top} prvcích\n\n" + table_main(summary, pairwise, top),
        f"## Vytížení při {top} prvcích (VO1)\n\nCPU v jádrech (může přesáhnout 1), ostatní jako podíl "
        "času ustáleného okna. Vytížení grafické karty je na macOS celosystémové (D7).\n\n" + table_cpu(cpu_runs, top),
        "## Práh počtu prvků (VO5)\n\nNejvyšší počet prvků, do kterého drží medián podíl alespoň 0,9 "
        "na každé nižší úrovni.\n\n" + table_sweep(threshold, sweep_runs),
        "## Baterie proti síti (D5, D15)\n\nScéna grid, 2000 prvků; baterie = bloky battery a battery-2, "
        "prvních 10 platných běhů na techniku.\n\n" + table_pair(mains, "Baterie", "Síť"),
        "## Úsporný režim proti baterii (D15)\n\nScéna grid, 2000 prvků; Režim nízké spotřeby zapnutý "
        "ve všech bězích.\n\n" + table_pair(lpm, "Úsporný režim", "Baterie"),
        "## Citlivostní analýza VO1 (D8, D17)\n\n" + table_sensitivity(cpu_runs, d8, d17),
        "## Animace přes left a top proti raf (D9)\n\nScéna grid; posun = left/top minus raf.\n\n"
        + table_left_top(left_top),
        "## Samostatný režim\n\n" + table_separate(out_dir),
    ]
    (folder / "tabulky.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    runs_total = summary["validRuns"]
    (folder / "popisky.md").write_text(FINAL_CAPTIONS.format(top=top, runs=runs_total, sweep=len(sweep_runs)), encoding="utf-8")
    print(f"written to {folder}")


FINAL_CAPTIONS = """# Popisky grafů

Číslo grafu doplň podle pořadí v práci. Zdroj u všech: vlastní zpracování.
Závěrečné měření, MacBook Air M3, vestavěný displej 60 Hz.

## displej-a-hlavni-vlakno

Graf N: Podíl dosažené a dosažitelné snímkové frekvence na displeji a v hlavním
vlákně podle počtu prvků (medián deseti běhů na kombinaci, celkem {runs} běhů).
Zdroj: vlastní zpracování

## vytizeni-cpu-{top}

Graf N: Vytížení CPU vykreslovacího procesu při {top} prvcích (body: jednotlivé
běhy, čárka: medián deseti běhů). Zdroj: vlastní zpracování

## prah-poctu-prvku

Graf N: Podíl dosažené a dosažitelné snímkové frekvence podle počtu prvků ve
scéně grid, s prahem 0,9 (medián deseti běhů na kombinaci, {sweep} běhů). Zdroj:
vlastní zpracování

## usporny-rezim

Graf N: Podíl dosažené a dosažitelné snímkové frekvence na baterii bez
úsporného režimu a s ním, scéna grid, 2000 prvků (medián deseti běhů na
techniku a podmínku). Zdroj: vlastní zpracování

## left-top-hlavni-vlakno

Graf N: Podíl času hlavního vlákna při animaci přes transform (raf) a přes
left a top, scéna grid (medián deseti běhů na kombinaci). Zdroj: vlastní
zpracování
"""


def figure_devices(mac_dir: Path, other_dir: Path, folder: Path, complexity: int = 2000) -> None:
    """Display and main-thread share per technique on the reference Mac and a second device."""
    def med(out_dir: Path, metric: str) -> dict[tuple, float]:
        rows = read_csv(out_dir / "main-frames" / "runs.csv")
        rows = [r for r in rows if r["scene"] == "grid" and int(r["complexity"]) == complexity]
        return medians(rows, ("technique",), metric)

    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.7), sharey=True)
    other_display = med(other_dir, "moved_refresh_ratio")
    # Order by the second device's display share, worst at the bottom.
    techniques = sorted(ORDER, key=lambda t: other_display[(t,)])
    ys = range(1, len(techniques) + 1)
    for ax, (metric, title) in zip(axes, (("moved_refresh_ratio", "Snímky na displeji"),
                                          ("refresh_ratio", "Snímky hlavního vlákna"))):
        mac, other = med(mac_dir, metric), med(other_dir, metric)
        for y, technique in zip(ys, techniques):
            before, after = mac[(technique,)], other[(technique,)]
            ax.plot([before, after], [y, y], color=GRID, linewidth=2.5, zorder=1, solid_capstyle="round")
            ax.scatter([before], [y], s=28, color="white", edgecolors=INK_MUTED, linewidths=1.2, zorder=3,
                       label="MacBook Air M3" if y == 1 and ax is axes[0] else None)
            ax.scatter([after], [y], s=28, color=ACCENT, edgecolors="white", linewidths=0.8, zorder=4,
                       label="ASUS VivoBook 14" if y == 1 and ax is axes[0] else None)
            ax.annotate(comma(after, 2), (after, y), xytext=(-6, 0), textcoords="offset points",
                        ha="right", va="center", fontsize=7.5, color=INK)
        ax.set_yticks(list(ys), [LABELS[t] for t in techniques])
        ax.set_xlim(0, 1.05)
        ax.xaxis.set_major_formatter(decimal_comma(2))
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        ax.set_title(title)
        ax.set_xlabel("Podíl dosažené a dosažitelné frekvence")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower left", ncol=2, bbox_to_anchor=(0.2, 0.98))
    fig.tight_layout()
    save_stable(fig, folder, f"zarizeni-{complexity}")


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "final":
        final_main(Path(sys.argv[2]))
        return
    if len(sys.argv) == 4 and sys.argv[1] == "devices":
        # figures.py devices output/final output/final-windows-asus: graph into the first folder's figures/
        mac_dir, other_dir = Path(sys.argv[2]), Path(sys.argv[3])
        figure_devices(mac_dir, other_dir, mac_dir / "figures")
        print(f"written to {mac_dir / 'figures'}")
        return
    if len(sys.argv) == 4 and sys.argv[1] == "battery":
        # figures.py battery output/final-windows-asus output/final: battery against mains on one
        # device, graph into the second folder's figures/ next to the other thesis figures
        device_dir, figures_owner = Path(sys.argv[2]), Path(sys.argv[3])
        mains = read_csv(device_dir / "battery" / "battery_vs_mains.csv")
        figure_battery_mains(mains, figures_owner / "figures", f"{device_dir.name}-baterie")
        print(f"written to {figures_owner / 'figures'}")
        return
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out_dir = Path(sys.argv[1])
    folder = out_dir / "figures"
    folder.mkdir(parents=True, exist_ok=True)

    summary, runs = load(out_dir)
    top = max(c["complexity"] for c in summary["combinations"] if c["scene"] in SCENES)

    ratio_by_complexity(summary, folder)
    run_distribution(runs, folder, top)
    frame_length(summary, folder, top)

    pilot = ("\n**Pilotní data. Tyto grafy do práce nepatří, slouží k odladění vzhledu.**\n"
             if summary["dataset"] != "final" else "")
    (folder / "popisky.md").write_text(CAPTIONS.format(top=top, pilot=pilot), encoding="utf-8")
    print(f"written to {folder}")


if __name__ == "__main__":
    main()
