#!/usr/bin/env python3
"""Shared plotting style and small statistics helpers for the paper figures.

Kept separate from `make_figures.py` so the *look* of a figure and the *data*
in it are edited in different places. Every colour is Okabe-Ito, which is
distinguishable under the three common forms of colour blindness and also
survives greyscale printing at the lightness values chosen here.
"""

from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt

# Okabe-Ito. Named by role, not by hue, so a palette swap is one edit.
BLUE = "#0072B2"    # has facts / control arm / intact
VERM = "#D55E00"    # zero facts / broken arm
GREEN = "#009E73"   # rescued by the violation count
ORANGE = "#E69F00"  # secondary model
PURPLE = "#CC79A7"  # refuted control
GREY = "#5A5A5A"
LIGHT = "#D9D9D9"

# NeurIPS style is single-column with a 5.5in text block.
TEXTWIDTH = 5.5
HALFWIDTH = 2.68


def use_paper_style() -> None:
    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "STIX Two Text", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8,
        "axes.labelsize": 8,
        "axes.titlesize": 8,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "legend.frameon": False,
        "figure.dpi": 200,
        "savefig.dpi": 400,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42,   # embed TrueType, not Type3: many venues require it
        "ps.fonttype": 42,
    })


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval, as (lower, upper) on the 0-1 scale.

    Wilson rather than normal-approximation because most cells here sit at or
    near 0 and 1, where the normal interval runs outside [0,1] and understates
    uncertainty at exactly the values this paper reports.
    """
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z / d * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return (max(0.0, c - h), min(1.0, c + h))


def err(k: int, n: int) -> tuple[float, float]:
    """Wilson interval expressed as matplotlib yerr offsets from the point."""
    lo, hi = wilson(k, n)
    p = k / n if n else 0.0
    return (max(0.0, p - lo), max(0.0, hi - p))


def pstar(p: float) -> str:
    """Significance annotation. 'n.s.' is written out; stars are never bare."""
    if p != p:
        return ""
    if p < 1e-4:
        return "$p$ < 10$^{-4}$"
    if p < 0.05:
        return f"$p$ = {p:.3g}"
    return f"$p$ = {p:.2f} (n.s.)"


def bracket(ax, x1: float, x2: float, y: float, text: str, dy: float = 0.03,
            fs: float = 7.0, color: str = "#333333") -> None:
    """A significance bracket spanning x1..x2 at height y."""
    ax.plot([x1, x1, x2, x2], [y, y + dy, y + dy, y], lw=0.6, c=color,
            clip_on=False, solid_joinstyle="miter")
    ax.text((x1 + x2) / 2, y + dy * 1.15, text, ha="center", va="bottom",
            fontsize=fs, color=color, clip_on=False)


def headroom(ax, ymax: float = 1.32, top: float = 1.0) -> None:
    """Make room above the data for brackets without stretching the y axis.

    Significance brackets need vertical space that is not part of the data
    range. Extending ylim alone would draw an axis running past 100%, which
    is wrong; clipping the spine to the real range keeps the extra space
    blank rather than implying measurable values live up there.
    """
    ax.set_ylim(0, ymax)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.spines["left"].set_bounds(0, top)


def pct_labels(ax, axis: str = "y") -> None:
    fmt = mpl.ticker.FuncFormatter(lambda v, _: f"{int(round(v * 100))}")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def nlabel(ax, x: float, k: int, n: int, p: float, hi: float, fs: float = 6.0,
           rot: float = 0.0) -> None:
    """Write "k/n" on a bar without colliding with its error bar.

    Inside the foot of the bar when the bar is tall enough to hold it: that
    strip is the only region of a bar chart guaranteed to be clear, because
    error bars live at the top and brackets live above them. Short bars fall
    back to above the whisker. `rot=90` is for grouped bars narrow enough that
    a horizontal count would run into its neighbour.
    """
    txt = f"{k}/{n}"
    floor = 0.30 if rot else 0.22
    if p >= floor:
        ax.text(x, 0.03, txt, ha="center", va="bottom", fontsize=fs, color="white",
                rotation=rot, zorder=5)
    else:
        ax.text(x, p + hi + 0.025, txt, ha="center", va="bottom", fontsize=fs, color="#333333")


def group_axis(ax, groups: list[str], arms: list[str], width: float, gap: float = 0.16,
               fs_arm: float = 6.4, fs_grp: float = 7.5) -> list[list[float]]:
    """Label grouped bars on the axis itself instead of in a legend.

    Returns bar x-positions as [group][arm]. Legends are the wrong tool for
    two-or-three-bar groups in a four-page paper: they need clear space inside
    the axes, and every panel here has brackets or ceiling bars occupying it.
    Naming each bar under itself costs no interior space and removes the
    reader's colour-to-label lookup entirely.
    """
    n = len(arms)
    xs = [[g + (i - (n - 1) / 2) * width for i in range(n)] for g in range(len(groups))]
    flat = [x for row in xs for x in row]
    ax.set_xticks(flat, arms * len(groups), fontsize=fs_arm)
    ax.tick_params(axis="x", length=0, pad=1.5)
    for g, name in enumerate(groups):
        ax.text(g, -gap, name, transform=ax.get_xaxis_transform(), ha="center", va="top",
                fontsize=fs_grp)
    ax.set_xlim(-0.5, len(groups) - 0.5)
    return xs


def key(ax, ncol: int = 2, fs: float = 6.6, y: float = 1.02) -> None:
    """Put the legend in the strip between the axes and the title.

    Every panel here either reaches 100% or carries a significance bracket, so
    the interior corners a legend normally occupies are already spoken for.
    Sitting the legend above the axes costs a little height and nothing else,
    and keeps each panel's key next to the panel rather than shared across two
    that plot different series.
    """
    h, lab = ax.get_legend_handles_labels()
    if not h:
        return
    ax.legend(h, lab, loc="lower left", bbox_to_anchor=(-0.02, y), ncol=ncol, fontsize=fs,
              handlelength=1.0, handletextpad=0.5, borderpad=0.0, columnspacing=1.1,
              labelspacing=0.2, borderaxespad=0.0)
    # The title has to clear however many rows the legend wrapped to, so it is
    # re-applied here rather than left to a hand-tuned pad that goes wrong the
    # moment a label is reworded.
    rows = -(-len(lab) // ncol)
    ax.set_title(ax.get_title(loc="left"), loc="left", pad=5 + 9.5 * rows)


def sublevel(ax, spans: list[tuple[float, float, str]], y: float = -0.19,
             fs: float = 6.2, color: str = "#5A5A5A") -> None:
    """A second row of x labels naming what a span of groups has in common."""
    tr = ax.get_xaxis_transform()
    for x0, x1, text in spans:
        ax.plot([x0, x1], [y, y], transform=tr, color=color, lw=0.5, clip_on=False)
        ax.text((x0 + x1) / 2, y - 0.03, text, transform=tr, ha="center", va="top",
                fontsize=fs, color=color, clip_on=False)


def inline_key(ax, x: float, y: float, marker: str, text: str, color: str = "#5A5A5A",
               fs: float = 6.2) -> None:
    """A one-item marker key placed in data coordinates, for the headroom strip."""
    ax.plot([x], [y], marker=marker, ms=3.0, mfc="white", mec=color, mew=0.7, lw=0,
            clip_on=False, zorder=6)
    ax.text(x + 0.06, y, text, ha="left", va="center", fontsize=fs, color=color, clip_on=False)


def save(fig, name: str, outdir: str = "figures") -> list[str]:
    paths = []
    for ext in ("pdf", "png"):
        p = f"{outdir}/{name}.{ext}"
        fig.savefig(p)
        paths.append(p)
    plt.close(fig)
    return paths
