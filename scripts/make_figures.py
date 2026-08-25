#!/usr/bin/env python3
"""Regenerates every figure in the paper, straight from `outputs/`.

    python scripts/make_figures.py                    # all figures
    python scripts/make_figures.py --only ladder      # one of them
    python scripts/make_figures.py --check            # numbers only, no rendering

Why it is built this way. The project's rule is that no measurement is typed
by hand -- `report_all_results.py` regenerates RESULTS.md so a table cannot
drift from the data. A figure is a table with the digits hidden, so it needs
the same guarantee and needs it more: a wrong bar height is invisible in a
way a wrong digit is not.

So this module imports its loaders FROM `report_all_results` rather than
reimplementing them. `rate()`, `episodes()`, `reversions()` and `fisher()`
are the same functions that produce RESULTS.md, including the
sibling-directory prefix guard that a bare glob lacks -- so a figure and its
table are two renderings of one computation and cannot disagree.

Every plotted value is also written to `figures/figure_data.json`, so any bar
in any panel traces back to a number that can be checked against RESULTS.md
without reading this code.

The figure set covers both findings, at more panels than four pages will
hold. Which ones ship is a framing decision, not a rendering one:

    fig1_ladder        setup: feedback quantity is not the governing axis
    fig2_availability  finding A: minimal pair, and generation as mechanism
    fig3_plausibility  finding A's refuted control (half width, droppable)
    fig4_rulecount     finding B: the effect, the failed dose prediction,
                       and the second-environment replication
    fig5_mechanism     finding B: the causal test and the dissociation
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from math import erfc, log  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
from figstyle import (  # noqa: E402
    BLUE,
    GREEN,
    GREY,
    HALFWIDTH,
    LIGHT,
    ORANGE,
    PURPLE,
    TEXTWIDTH,
    VERM,
    bracket,
    err,
    group_axis,
    headroom,
    key,
    nlabel,
    pct_labels,
    pstar,
    save,
    sublevel,
    use_paper_style,
)
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from report_all_results import (  # noqa: E402
    OPACITY_ROOTS,
    RC,
    cmh,
    episodes,
    fisher,
    mannwhitney,
    odds_ratio,
    power_at,
    rate,
    reversions,
    solved,
)

RCV = "outputs/rulecount_vehicle"
OUT = Path("figures")
REC: dict = {}


def record(fig: str, **kw) -> None:
    REC.setdefault(fig, {}).update(kw)


def cell(root: str, op: int) -> dict:
    """A solve-rate cell as a plain dict, so it lands in figure_data.json."""
    k, n = rate(root, op)
    return {"k": k, "n": n, "p": (k / n if n else float("nan")), "root": root, "opacity": op}


def fcells(a: dict, b: dict) -> float:
    return fisher(a["k"], a["n"] - a["k"], b["k"], b["n"] - b["k"])


def ipct(k: int, n: int) -> str:
    """Percent as an integer, floored -- the SAME convention as `pct()` in
    report_all_results. Rounding half-up here instead would have printed 99%
    on a figure whose table says 98%, which is precisely the silent drift
    between a figure and its table that this module exists to prevent."""
    return f"{100 * k // n}%" if n else "—"


def bars(ax, xs, cells, color, width=0.30, label=None, rot=0.0, fs=6.0):
    """Bars with Wilson intervals and collision-free n labels."""
    ps = [c["p"] for c in cells]
    lo = [err(c["k"], c["n"])[0] for c in cells]
    hi = [err(c["k"], c["n"])[1] for c in cells]
    ax.bar(xs, ps, width, color=color, label=label, linewidth=0)
    # A 0/n cell draws no bar at all, which reads as "no data" rather than
    # "measured, and it was zero". A stub on the baseline keeps the arm and its
    # colour visible; several of the strongest cells in this paper are zeros.
    for x, c in zip(xs, cells, strict=True):
        if c["k"] == 0 and c["n"]:
            ax.plot([x - width / 2, x + width / 2], [0.008, 0.008], color=color, lw=1.4,
                    solid_capstyle="butt", zorder=4)
    ax.errorbar(xs, ps, yerr=[lo, hi], fmt="none", ecolor="#3A3A3A", elinewidth=0.6, capsize=1.5)
    for x, c, h in zip(xs, cells, hi, strict=True):
        nlabel(ax, x, c["k"], c["n"], c["p"], h, fs=fs, rot=rot)


# --------------------------------------------------------------- fig: ladder
def subcap(ax, text: str, y: float = 1.005) -> None:
    """A small grey line under a panel title naming environment, model and n.

    Added after review: every panel plotted a rate without saying which
    environment or model produced it, or how many episodes each point rests
    on. A reader could get that from the caption, but a figure that cannot be
    read on its own gets misread when it is lifted into a talk or skimmed.
    """
    ax.text(0.0, y, text, transform=ax.transAxes, ha="left", va="bottom",
            fontsize=5.9, color="#6A6A6A")


def innernote(ax, text: str, x: float = 0.02, y: float = 0.93, ha: str = "left") -> None:
    """Same purpose as subcap, placed inside the axes.

    Panels that carry a legend have no free band between title and plot: a
    line placed there lands on top of one or the other. These panels have
    white space inside instead, next to the near-zero bars.
    """
    ax.text(x, y, text, transform=ax.transAxes, ha=ha, va="top",
            fontsize=5.9, color="#6A6A6A", linespacing=1.3)


def fig_ladder():
    """Setup: how much the feedback says is not what governs recovery."""
    OPS = [0, 1, 2, 3, 4, 5, 6, 9]
    g = OPACITY_ROOTS[("vehicle_form", "grok")]
    cs = {o: cell(g, o) for o in OPS}
    have = [o for o in OPS if cs[o]["n"]]
    some = [sum(cs[o]["k"] for o in (0, 1, 2, 3)), sum(cs[o]["n"] for o in (0, 1, 2, 3))]
    none = [sum(cs[o]["k"] for o in (4, 5, 6, 9)), sum(cs[o]["n"] for o in (4, 5, 6, 9))]
    p_block = fisher(some[0], some[1] - some[0], none[0], none[1] - none[0])

    envs = ["form_rules", "vehicle_form", "billing_form"]
    models = [("grok", "grok-4.3", BLUE), ("deepseek", "DeepSeek-V4-Flash", ORANGE)]
    op9 = {(e, m): cell(OPACITY_ROOTS[(e, m)], 9) for e in envs for m, _, _ in models}
    aside = {e: cell(OPACITY_ROOTS[(e, "gpt5mini")], 9) for e in envs}
    record("ladder", vehicle_grok_by_opacity={str(o): cs[o] for o in have},
           block_ge1_fact={"k": some[0], "n": some[1]}, block_0_facts={"k": none[0], "n": none[1]},
           block_fisher=p_block, opacity9_by_env_model={f"{e}/{m}": v for (e, m), v in op9.items()},
           gpt5mini_opacity9_not_plotted=aside)

    fig, (axL, axR) = plt.subplots(1, 2, figsize=(TEXTWIDTH, 2.05),
                                   gridspec_kw={"width_ratios": [1.18, 1.0], "wspace": 0.34})

    xs = list(range(len(have)))
    split = sum(1 for o in have if o <= 3) - 0.5
    axL.axvspan(split, len(have) - 0.5, color=LIGHT, alpha=0.45, lw=0, zorder=0)
    ys = [cs[o]["p"] for o in have]
    lo = [err(cs[o]["k"], cs[o]["n"])[0] for o in have]
    hi = [err(cs[o]["k"], cs[o]["n"])[1] for o in have]
    axL.errorbar(xs, ys, yerr=[lo, hi], fmt="o", ms=3.2, color="#1A1A1A", ecolor="#7A7A7A",
                 elinewidth=0.6, capsize=1.5, zorder=3, lw=0)
    for x0, x1, blk, col, name in ((-0.42, split, some, BLUE, "names $\\geq$1 fact"),
                                   (split, len(have) - 0.42, none, VERM, "names nothing")):
        axL.hlines(blk[0] / blk[1], x0, x1, color=col, lw=1.2, zorder=2)
        axL.text((x0 + x1) / 2, 0.05, f"{name}\n{ipct(*blk)} ({blk[0]}/{blk[1]})", ha="center",
                 va="bottom", fontsize=6.6, color=col, linespacing=1.35)
    bracket(axL, split / 2 - 0.21, (split + len(have) - 0.5) / 2, 1.10, pstar(p_block), dy=0.05)
    axL.set_xticks(xs, [str(o) for o in have])
    axL.set_xlim(-0.5, len(have) - 0.5)
    headroom(axL, 1.30)
    # the opacity number is meaningless on its own -- spell out how many facts
    # about the violated constraint each rung actually names
    FACTS = {0: "4", 1: "3", 2: "2", 3: "1", 4: "0", 5: "0", 6: "0", 9: "0"}
    for x, o in zip(xs, have):
        axL.text(x, -0.175, FACTS[o], transform=axL.get_xaxis_transform(),
                 ha="center", va="top", fontsize=6.0, color="#6A6A6A")
    axL.text(-0.52, -0.175, "facts named:", transform=axL.get_xaxis_transform(),
             ha="right", va="top", fontsize=5.9, color="#6A6A6A")
    axL.set_xlabel("feedback opacity level", labelpad=11)
    axL.set_ylabel("exception solved (%)")
    axL.set_title("(a) one fact is worth as much as four", loc="left", pad=15)
    subcap(axL, "vehicle_form · grok-4.3 · n = 20 episodes per rung")
    pct_labels(axL)

    w = 0.32
    for i, (m, lab, col) in enumerate(models):
        bars(axR, [x + (i - 0.5) * w for x in range(len(envs))],
             [op9[(e, m)] for e in envs], col, w, label=lab, rot=90)
    axR.set_xticks(range(len(envs)), [e.replace("_", "\n") for e in envs])
    axR.set_xlim(-0.5, len(envs) - 0.5)
    headroom(axR, 1.12)
    axR.set_ylabel("exception solved (%)")
    axR.set_title("(b) same message, different recovery", loc="left", pad=15)
    innernote(axR, "at opacity 9 every environment\nreturns the literal \"Error.\"\nn = 20 per bar", y=0.88)
    key(axR, ncol=2)
    pct_labels(axR)
    return fig, "fig1_ladder"


# --------------------------------------------------------- fig: availability
def fig_availability():
    """Finding A: a minimal pair, and generation as the mechanism behind it."""
    models = [("grok", "grok-4.3"), ("deepseek", "DeepSeek-V4-Flash")]
    d = {}
    for m, _ in models:
        for arm, root in (("original", f"outputs/isolation2_billing_opacity_sweep/{m}"),
                          ("counterfactual", f"outputs/counterfactual_billing/{m}")):
            for op in (0, 9):
                d[(m, arm, op)] = cell(root, op)
    ps = {(m, op): fcells(d[(m, "original", op)], d[(m, "counterfactual", op)])
          for m, _ in models for op in (0, 9)}

    gen: dict[str, list[int]] = {}
    for f in sorted(Path("outputs").glob("hypothesis_generation*/generation.json")):
        for r in json.loads(f.read_text()):
            c = gen.setdefault(r["env"], [0, 0])
            c[0] += r["rank"] is not None
            c[1] += 1
    envs = ["form_rules", "vehicle_form", "billing_form"]
    solve = {e: cell(OPACITY_ROOTS[(e, "grok")], 9) for e in envs}
    envs = sorted(envs, key=lambda e: solve[e]["p"])
    record("availability", minimal_pair={f"{m}/{a}/op{o}": v for (m, a, o), v in d.items()},
           minimal_pair_fisher={f"{m}/op{o}": v for (m, o), v in ps.items()},
           grok_opacity9={e: solve[e] for e in envs},
           generation={e: {"k": gen[e][0], "n": gen[e][1], "p": gen[e][0] / gen[e][1]}
                       for e in envs if e in gen},
           generation_model_note="generation probe default model is grok-4.3; "
                                 "generation.json does not record it")

    fig, (axL, axR) = plt.subplots(1, 2, figsize=(TEXTWIDTH, 2.05),
                                   gridspec_kw={"wspace": 0.34})
    w = 0.34
    xs = group_axis(axL, ["grok-4.3", "DeepSeek-V4-Flash"], ["original", "flipped"], w, gap=0.11,
                    fs_arm=6.4, fs_grp=7.0)
    for i, (arm, col) in enumerate((("original", BLUE), ("counterfactual", VERM))):
        col_xs = [row[i] for row in xs]
        bars(axL, col_xs, [d[(m, arm, 9)] for m, _ in models], col, w)
        axL.plot(col_xs, [d[(m, arm, 0)]["p"] for m, _ in models], marker="D", ms=3.0, mfc="white",
                 mec=GREY, mew=0.7, ls="none", color=GREY, zorder=5, clip_on=False,
                 label="same arm at opacity 0" if i == 0 else None)
    for x, (m, _) in enumerate(models):
        bracket(axL, xs[x][0], xs[x][1], 1.06, pstar(ps[(m, 9)]), dy=0.05)
    headroom(axL, 1.22)
    axL.set_ylabel("exception solved (%)")
    axL.set_title("(a) identical form, rule direction flipped (billing_form)",
                  loc="left", pad=15)
    key(axL, ncol=1)
    pct_labels(axL)

    w = 0.32
    bars(axR, [x - w / 2 for x in range(len(envs))], [solve[e] for e in envs], BLUE, w,
         label="solves it (opacity 9)", rot=90)
    bars(axR, [x + w / 2 for x in range(len(envs))],
         [{"k": gen[e][0], "n": gen[e][1], "p": gen[e][0] / gen[e][1]} for e in envs], GREEN, w,
         label="proposes it, blind", rot=90)
    axR.set_xticks(range(len(envs)), [e.replace("_", "\n") for e in envs])
    axR.set_xlim(-0.5, len(envs) - 0.5)
    headroom(axR, 1.12)
    axR.set_ylabel("rate (%)")
    axR.set_title("(b) recovery tracks unaided generation", loc="left", pad=15)
    innernote(axR, "grok-4.3\nsolve n = 20/env\nprobe n = 25/env", y=0.99)
    key(axR, ncol=2)
    pct_labels(axR)
    return fig, "fig2_availability"


# -------------------------------------------------------- fig: plausibility
def fig_plausibility():
    """Finding A's refuted control: what raters say does not order the data."""
    doc = json.loads(Path("outputs/rule_plausibility/ratings.json").read_text())
    plaus = {r["rule_id"]: r for r in doc.get("rules", [])}
    envs = ["form_rules", "vehicle_form", "billing_form"]
    solve = {e: cell(OPACITY_ROOTS[(e, "grok")], 9) for e in envs}
    envs = sorted(envs, key=lambda e: solve[e]["p"])
    record("plausibility",
           plausibility={k: {"mean": v["mean"], "sd": v.get("sd"), "n": v["n"],
                             "kind": v.get("kind")} for k, v in plaus.items()},
           ordering_held=doc.get("ordering_held"),
           grok_opacity9={e: solve[e] for e in envs})

    fig, ax = plt.subplots(figsize=(HALFWIDTH, 2.05))
    for kind, txt in (("control_high", "invented plausible controls"),
                      ("control_low", "invented arbitrary controls")):
        vals = [v["mean"] for v in plaus.values() if v.get("kind") == kind]
        if not vals:
            continue
        m = st.mean(vals)
        ax.axhline(m, color=GREY, lw=0.6, ls=(0, (3, 2)), zorder=1)
        ax.text(len(envs) - 0.55, m + 0.09, txt, ha="right", va="bottom", fontsize=6.2, color=GREY)
    means = [plaus[e]["mean"] for e in envs]
    sds = [plaus[e].get("sd", 0.0) for e in envs]
    ax.plot(range(len(envs)), means, lw=0.9, color=PURPLE, alpha=0.5, zorder=2)
    ax.errorbar(range(len(envs)), means, yerr=sds, fmt="D", ms=3.6, color=PURPLE,
                ecolor="#7A7A7A", elinewidth=0.6, capsize=1.5, lw=0, zorder=3)
    ax.annotate("", xy=(2, means[2] + 0.18), xytext=(1, means[1] + 0.18),
                arrowprops=dict(arrowstyle="->", color=VERM, lw=0.9, shrinkA=3, shrinkB=3))
    ax.text(1.5, max(means[1], means[2]) + 0.42, "inverted", ha="center", fontsize=6.8, color=VERM)
    ax.set_xticks(range(len(envs)), [e.replace("_", "\n") for e in envs])
    ax.set_xlim(-0.5, len(envs) - 0.5)
    # The low control anchors sit at exactly 1.00, so the axis has to start
    # below the scale floor for their reference line to be visible at all.
    ax.set_ylim(0.72, 7.35)
    ax.set_yticks(range(1, 8))
    ax.spines["left"].set_bounds(1, 7)
    ax.set_ylabel("rated plausibility (1–7)")
    ax.set_xlabel("environments, ordered by solve rate $\\rightarrow$")
    ax.set_title("rated plausibility, refuted", loc="left", pad=5)
    subcap(ax, "blind raters, grok-4.3 · n = 20 ratings per rule · scale 1–7", y=1.02)
    return fig, "fig3_plausibility"


# ------------------------------------------------------------ fig: rule count
def fig_rulecount():
    """Finding B: the effect, the falsified dose prediction, the replication."""
    SERIES = [("1field", 1), ("2field", 2), ("1rule", 3), ("2rule", 4)]
    bill = {a: {op: cell(f"{RC}/grok/{a}", op) for op in (0, 9)} for a, _ in SERIES}
    veh = {a: {op: cell(f"{RCV}/grok/{a}", op) for op in (0, 9)} for a in ("1rule", "2rule")}
    p_bill = {op: fcells(bill["1rule"][op], bill["2rule"][op]) for op in (0, 9)}
    p_veh = {op: fcells(veh["1rule"][op], veh["2rule"][op]) for op in (0, 9)}
    record("rulecount", billing_series={f"{a}/op{o}": bill[a][o] for a, _ in SERIES for o in (0, 9)},
           vehicle={f"{a}/op{o}": veh[a][o] for a in veh for o in (0, 9)},
           billing_fisher_1rule_vs_2rule=p_bill, vehicle_fisher_1rule_vs_2rule=p_veh)

    fig, (axL, axR) = plt.subplots(1, 2, figsize=(TEXTWIDTH, 2.05),
                                   gridspec_kw={"width_ratios": [1.12, 1.0], "wspace": 0.34})
    xs = [nf for _, nf in SERIES]
    for op, col, lab, off, mk in ((0, BLUE, "opacity 0 (fields named)", -0.045, "s"),
                                  (9, VERM, "opacity 9 (\"Error.\")", 0.045, "o")):
        ys = [bill[a][op]["p"] for a, _ in SERIES]
        lo = [err(bill[a][op]["k"], bill[a][op]["n"])[0] for a, _ in SERIES]
        hh = [err(bill[a][op]["k"], bill[a][op]["n"])[1] for a, _ in SERIES]
        axL.errorbar([x + off for x in xs], ys, yerr=[lo, hh], fmt=f"{mk}-", ms=3.0, lw=1.0,
                     color=col, ecolor="#7A7A7A", elinewidth=0.6, capsize=1.5, label=lab)
    axL.axvline(3.5, color=GREY, lw=0.6, ls=(0, (3, 2)), zorder=0)
    axL.annotate("a second submit-and-observe\ncycle becomes necessary",
                 xy=(3.55, 0.30), xytext=(3.42, 0.30), ha="right", va="center",
                 fontsize=6.3, color=GREY,
                 arrowprops=dict(arrowstyle="->", color=GREY, lw=0.6, shrinkA=1, shrinkB=1))
    axL.set_xticks(xs, [str(n) for n in xs])
    axL.set_xlim(0.6, 4.4)
    headroom(axL, 1.18)
    axL.set_xlabel("fields the repair must clear")
    axL.set_ylabel("exception solved (%)")
    axL.set_title("(a) a step, not a dose (billing_form)", loc="left", pad=14.5)
    subcap(axL, "grok-4.3 · n = 20 per point (80 at 4 fields)")
    axL.legend(loc="lower left", bbox_to_anchor=(-0.02, -0.03), handlelength=1.5,
               handletextpad=0.5, borderpad=0.0, labelspacing=0.25)
    pct_labels(axL)

    groups = [("billing_form", bill, p_bill), ("vehicle_form", veh, p_veh)]
    w = 0.30
    xs = group_axis(axR, [g for g, _, _ in groups], ["1 rule", "2 rules"], w, gap=0.11,
                    fs_arm=6.4, fs_grp=7.0)
    for gi, (_, dd, pv) in enumerate(groups):
        for ai, (arm, col) in enumerate((("1rule", BLUE), ("2rule", VERM))):
            x = xs[gi][ai]
            bars(axR, [x], [dd[arm][9]], col, w)
            axR.plot([x], [dd[arm][0]["p"]], marker="D", ms=3.0, mfc="white", mec=GREY,
                     mew=0.7, ls="none", color=GREY, zorder=5, clip_on=False,
                     label="same arm at opacity 0" if gi == 0 and ai == 0 else None)
        bracket(axR, xs[gi][0], xs[gi][1], 1.06, pstar(pv[9]), dy=0.05)
    headroom(axR, 1.22)
    axR.set_ylabel("exception solved (%)")
    axR.set_title("(b) and it replicates", loc="left", pad=15)
    key(axR, ncol=1)
    pct_labels(axR)
    return fig, "fig4_rulecount"


# ------------------------------------------------------------- fig: mechanism
def fig_mechanism():
    """Finding B's causal test: the count rescues invisibility and nothing else."""
    GROUPS = [
        ("2 rules\ngrok", f"{RC}/grok/2rule", f"{RC}/grok/2rule_count", "invisible progress"),
        ("2 rules\ndeepseek", f"{RC}/deepseek/2rule", f"{RC}/deepseek/2rule_count",
         "invisible progress"),
        ("counterfactual\ngrok", "outputs/counterfactual_billing/grok",
         "outputs/counterfactual_billing/grok_count", "rule unavailable"),
    ]
    d = [(lab, cell(a, 9), cell(b, 9), kind) for lab, a, b, kind in GROUPS]
    d = [t for t in d if t[1]["n"] and t[2]["n"]]
    ps = [fcells(a, b) for _, a, b, _ in d]

    rev = {(m, arm): [reversions(e) for e in episodes(f"{RC}/{m}/{arm}")
                      if e.get("is_exception_task") and e.get("feedback_opacity") == 9]
           for m in ("grok", "deepseek") for arm in ("2rule", "2rule_count")}
    ra, rb = rev[("grok", "2rule")], rev[("grok", "2rule_count")]
    z, pz = mannwhitney(ra, rb)

    # The across-model analysis: the per-model pair alone reads as a failed
    # replication, and the stratified test is what the design actually asks.
    strata, ors = [], {}
    for m in ("grok", "deepseek"):
        pl, co = rate(f"{RC}/{m}/2rule", 9), rate(f"{RC}/{m}/2rule_count", 9)
        cells = (co[0], co[1] - co[0], pl[0], pl[1] - pl[0])
        strata.append(cells)
        ors[m] = odds_ratio(*cells)
    chi2, p_cmh = cmh(strata)
    (_, _, _, se1), (_, _, _, se2) = ors["grok"], ors["deepseek"]
    z_hom = (log(ors["grok"][0]) - log(ors["deepseek"][0])) / (se1 * se1 + se2 * se2) ** 0.5
    p_hom = erfc(abs(z_hom) / 2 ** 0.5)
    dp, dc = rate(f"{RC}/deepseek/2rule", 9), rate(f"{RC}/deepseek/2rule_count", 9)
    pw = power_at(dp[0] / dp[1], dc[0] / dc[1], dp[1], dc[1])

    # the other half of the chain: does the behaviour predict the outcome?
    chain = {}
    for m in ("grok", "deepseek"):
        g = [[0, 0], [0, 0]]
        for e in episodes(f"{RC}/{m}/2rule"):
            if not e.get("is_exception_task") or e.get("feedback_opacity") != 9:
                continue
            c = g[1 if reversions(e) > 0 else 0]
            c[0] += solved(e)
            c[1] += 1
        chain[m] = {"never_reverted": {"k": g[0][0], "n": g[0][1]},
                    "reverted": {"k": g[1][0], "n": g[1][1]},
                    "fisher": fisher(g[0][0], g[0][1] - g[0][0], g[1][0], g[1][1] - g[1][0])}

    record("mechanism",
           arms={lab.replace("\n", " "): {"plain": a, "count": b, "limited_by": kind, "fisher": p}
                 for (lab, a, b, kind), p in zip(d, ps, strict=True)},
           across_models={"cmh_chi2": chi2, "cmh_p": p_cmh,
                          "odds_ratios": {m: {"or": v[0], "lo": v[1], "hi": v[2]}
                                          for m, v in ors.items()},
                          "homogeneity_z": z_hom, "homogeneity_p": p_hom,
                          "deepseek_power_at_run_n": pw},
           reversion_incidence={f"{m}/{arm}": {"k": sum(1 for v in rev[(m, arm)] if v > 0),
                                               "n": len(rev[(m, arm)]),
                                               "mean": st.mean(rev[(m, arm)]) if rev[(m, arm)] else 0.0}
                                for m, arm in rev},
           reversions={"plain": {"mean": st.mean(ra), "n": len(ra), "zero": sum(v == 0 for v in ra)},
                       "count": {"mean": st.mean(rb), "n": len(rb), "zero": sum(v == 0 for v in rb)},
                       "mannwhitney_z": z, "mannwhitney_p": pz},
           reverting_predicts_failure=chain)

    fig, (axL, axR) = plt.subplots(1, 2, figsize=(TEXTWIDTH, 2.55),
                                   gridspec_kw={"width_ratios": [1.30, 1.0], "wspace": 0.36})
    w = 0.30
    for i, (_lab, a, b, _) in enumerate(d):
        bars(axL, [i - w / 2], [a], VERM, w, label='"Error."' if i == 0 else None)
        bars(axL, [i + w / 2], [b], GREEN, w,
             label='"Error. (N issues remaining)"' if i == 0 else None)
        bracket(axL, i - w / 2, i + w / 2, 1.06, pstar(ps[i]), dy=0.05)
    axL.set_xticks(range(len(d)), [lab for lab, _, _, _ in d], fontsize=7.0)
    axL.set_xlim(-0.5, len(d) - 0.5)
    headroom(axL, 1.22)
    axL.set_ylabel("exception solved (%)")
    axL.set_title("(a) it rescues invisibility, not unavailability", loc="left", pad=15)
    key(axL, ncol=2)
    pct_labels(axL)
    sublevel(axL, [(-0.42, 1.44, "invisible partial progress"),
                   (1.56, 2.42, "unavailable rule")], y=-0.235)
    axL.plot([1.50, 1.50], [0.0, 1.12], color=GREY, lw=0.5, ls=(0, (2, 2)), zorder=0)

    # Both models here, deliberately. The standing criticism of this finding is
    # that its causal test is one model deep, and a grok-only panel restates
    # that criticism in pictures. Incidence rather than the count distribution,
    # so it is a proportion with the same Wilson intervals as every other panel.
    hb = 0.30
    xs2 = group_axis(axR, ["grok-4.3", "DeepSeek-V4-Flash"], ["plain", "+ count"], 0.42,
                     gap=0.11, fs_arm=6.4, fs_grp=6.8)
    inc = REC["mechanism"]["reversion_incidence"]
    for gi, m in enumerate(("grok", "deepseek")):
        for ai, (arm, col) in enumerate((("2rule", VERM), ("2rule_count", GREEN))):
            c = inc[f"{m}/{arm}"]
            bars(axR, [xs2[gi][ai]], [{"k": c["k"], "n": c["n"], "p": c["k"] / c["n"]}], col, hb)
        _, pv = mannwhitney(rev[(m, "2rule")], rev[(m, "2rule_count")])
        bracket(axR, xs2[gi][0], xs2[gi][1], 1.06, pstar(pv), dy=0.05)
    headroom(axR, 1.22)
    axR.set_ylabel("episodes that undid a correct edit (%)")
    axR.set_title("(b) it stops the reverting, on both models", loc="left", pad=15)
    subcap(axR, "billing_form 2-rule arm · opacity 9 · \"reverted\" = undid a correct edit")
    pct_labels(axR)
    return fig, "fig5_mechanism"


# ------------------------------------------------------------- fig: schematic
def fig_schematic():
    """The mechanism, drawn. Every quoted string is one the agents really saw.

    This is the only figure here that is not a plot, and it earns the space
    because the finding is a claim about what two situations look like FROM
    THE AGENT'S SIDE -- and the whole point is that they look the same. A bar
    chart can show that the solve rate moves; it cannot show why an agent
    would undo an edit that was right.

    The two message strings are checked against the episode logs rather than
    invented for the diagram: at opacity 9 the billing_form 2rule arm really
    does return "Error." and the counted arm really does return
    "Error. (1 issue remaining)" / "Error. (4 issues remaining)".
    """
    plain, count = cell(f"{RC}/grok/2rule", 9), cell(f"{RC}/grok/2rule_count", 9)
    ra = [reversions(e) for e in episodes(f"{RC}/grok/2rule")
          if e.get("is_exception_task") and e.get("feedback_opacity") == 9]
    rb = [reversions(e) for e in episodes(f"{RC}/grok/2rule_count")
          if e.get("is_exception_task") and e.get("feedback_opacity") == 9]
    record("schematic", plain=plain, count=count,
           reversion_mean={"plain": st.mean(ra), "count": st.mean(rb)},
           quoted_strings=["Error.", "Error. (1 issue remaining)",
                           "Error. (4 issues remaining)"],
           quoted_strings_source="verified against outputs/rulecount_billing/grok/"
                                 "{2rule,2rule_count} episode observations")

    fig, ax = plt.subplots(figsize=(TEXTWIDTH, 2.95))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    def box(x, y, w, h, text, ec, fc="white", fs=6.4, mono=False, lw=0.7):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.012",
                                    ec=ec, fc=fc, lw=lw, zorder=2))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, zorder=3,
                family="monospace" if mono else "serif", color="#1A1A1A", linespacing=1.4)

    def arrow(x0, y0, x1, y1, color=GREY, lw=0.7):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.12,head_length=0.28",
                                    color=color, lw=lw, shrinkA=1, shrinkB=1))

    EW, MW = 0.245, 0.245
    EX, MX, CX = 0.035, 0.375, 0.680
    for x, t in ((EX + EW / 2, "the agent's last edit"),
                 (MX + MW / 2, "what the form returns"),
                 (CX + 0.15, "what the agent infers")):
        ax.text(x, 0.985, t, ha="center", va="bottom", fontsize=6.6, color=GREY)
    ax.plot([0.02, 0.98], [0.975, 0.975], color="#CCCCCC", lw=0.6)

    for row, (ytop, ybot, label, col) in enumerate((
            (0.795, 0.635, "opacity 9", VERM),
            (0.335, 0.175, "opacity 9  +  violation count", GREEN))):
        ax.text(0.02, ytop + 0.128, label, ha="left", va="bottom", fontsize=7.0, color=col)
        box(EX, ytop, EW, 0.115,
            "cleared all 3 shipping fields\n(correct — notes still filled)", GREEN)
        box(EX, ybot, EW, 0.115, "retyped the email address\n(wrong — nothing cleared)", VERM)
        if row == 0:
            my = (ytop + ybot + 0.115) / 2 - 0.0575
            box(MX, my, MW, 0.115, '"Error."', "#8A8A8A", mono=True, fs=7.4, lw=1.0)
            arrow(EX + EW, ytop + 0.058, MX, my + 0.075)
            arrow(EX + EW, ybot + 0.058, MX, my + 0.040)
            ax.text(MX + MW / 2, my - 0.045, "byte-identical", ha="center", va="top",
                    fontsize=6.4, color=VERM)
            arrow(MX + MW, my + 0.058, CX - 0.012, my + 0.058)
            ax.text(CX, my + 0.058,
                    "the correct edit looks\njust as refuted as the wrong one,\nso the agent undoes it",
                    ha="left", va="center", fontsize=6.6, color="#1A1A1A", linespacing=1.5)
        else:
            box(MX, ytop, MW, 0.115, '"Error. (1 issue\n remaining)"', GREEN, mono=True, fs=6.8)
            box(MX, ybot, MW, 0.115, '"Error. (4 issues\n remaining)"', "#8A8A8A", mono=True, fs=6.8)
            arrow(EX + EW, ytop + 0.058, MX, ytop + 0.058)
            arrow(EX + EW, ybot + 0.058, MX, ybot + 0.058)
            ax.text(MX + MW / 2, ybot - 0.022, "distinguishable", ha="center", va="top",
                    fontsize=6.4, color=GREEN)
            my = (ytop + ybot + 0.115) / 2 - 0.0575
            arrow(MX + MW, ytop + 0.058, CX - 0.012, my + 0.075)
            arrow(MX + MW, ybot + 0.058, CX - 0.012, my + 0.040)
            ax.text(CX, my + 0.058,
                    "progress is observable,\nso the agent keeps the edit\nand clears what is left",
                    ha="left", va="center", fontsize=6.6, color="#1A1A1A", linespacing=1.5)

    ax.plot([0.02, 0.98], [0.545, 0.545], color="#CCCCCC", lw=0.6)
    ax.plot([0.02, 0.98], [0.095, 0.095], color="#CCCCCC", lw=0.6)
    ax.text(0.02, 0.045,
            f"measured: {ipct(plain['k'], plain['n'])} → {ipct(count['k'], count['n'])} solved  "
            f"({plain['k']}/{plain['n']} → {count['k']}/{count['n']}),   "
            f"reversions per episode {st.mean(ra):.2f} → {st.mean(rb):.2f}.   "
            "The count names no field and moves no opacity rung.",
            ha="left", va="center", fontsize=6.5, color="#333333")
    return fig, "fig0_schematic"


# ---------------------------------------------------------------- captions
def captions() -> str:
    """Draft captions, with their numbers pulled from what was actually plotted.

    Captions are the most drift-prone prose in a paper: they quote figures,
    they get reworded late, and nobody re-derives them. Generating them from
    the same REC dict the panels were drawn from means a caption cannot
    outlive the number it describes. The wording is a draft to edit; the
    digits are not.
    """
    d = REC
    def c(*path):
        o = d
        for k in path:
            o = o[k]
        return o
    def kn(o):
        return f"{o['k']}/{o['n']} ({100 * o['k'] // o['n']}%)"

    L = ["# Draft figure captions", "",
         "Generated by `scripts/make_figures.py` alongside the figures themselves, so",
         "every number here is the number that was plotted. Edit the wording freely;",
         "re-run rather than hand-correcting a figure.", "",
         "Conventions used throughout: error bars are 95% Wilson score intervals for a",
         "binomial proportion, chosen because most cells sit at or near 0 and 1 where a",
         "normal-approximation interval leaves [0,1]. Fisher exact tests are two-tailed.",
         "`standard` and `falsification` prompting are pooled; that pooling is licensed",
         "by a null across all seven arms (RESULTS.md §4).", ""]

    L += ["## Figure 0 — the mechanism (`fig0_schematic.pdf`)", "",
          "**The invisibility mechanism.** At the most opaque feedback rung the form",
          "returns the literal string `\"Error.\"`, so a correct-but-incomplete repair and",
          "an entirely wrong edit produce byte-identical responses. An agent that has just",
          "made the right edit therefore sees what looks like disconfirmation, and undoes",
          "it. Appending a violation count makes progress observable while naming no field",
          "and leaving the opacity rung unchanged: solve rate "
          f"{kn(c('schematic','plain'))} → {kn(c('schematic','count'))}, reversions per "
          f"episode {c('schematic','reversion_mean','plain'):.2f} → "
          f"{c('schematic','reversion_mean','count'):.2f}. Both quoted message strings are "
          "taken from the episode logs, not written for the diagram.", ""]

    lad = d["ladder"]
    gap = (100 * lad["block_ge1_fact"]["k"] // lad["block_ge1_fact"]["n"]
           - 100 * lad["block_0_facts"]["k"] // lad["block_0_facts"]["n"])
    L += ["## Figure 1 — the ladder (`fig1_ladder.pdf`)", "",
          "**Feedback quantity is not the governing axis.** (a) Exception-task solve rate "
          "in `vehicle_form` (grok-4.3) against feedback opacity; levels 0–3 name 4/3/2/1 "
          "facts about the violated constraint and levels 4–9 name none. Points are "
          "per-rung rates with 95% Wilson intervals; horizontal lines are the pooled rate "
          f"within each block. One named fact is worth as much as four "
          f"({kn(lad['vehicle_grok_by_opacity']['0'])} at four facts vs "
          f"{kn(lad['vehicle_grok_by_opacity']['3'])} at one, p = 1.00), while crossing to "
          f"zero facts costs {gap} points (p = {lad['block_fisher']:.1e}). The ladder is a threshold, "
          "not a dose. "
          "(b) At opacity 9 every environment returns the same string, yet recovery ranges "
          f"from {kn(lad['opacity9_by_env_model']['form_rules/grok'])} to "
          f"{kn(lad['opacity9_by_env_model']['billing_form/grok'])}. n = 20 per cell. "
          "gpt-5.4-mini-1 is omitted from (b): it is at 0/20 in all three environments at "
          "opacity 9 and at 11/20 in `billing_form` even at opacity 0, so it is at floor "
          "rather than informative about the contrast.", ""]

    av = d["availability"]
    L += ["## Figure 2 — availability (`fig2_availability.pdf`)", "",
          "**When the failure names nothing, recovery depends on whether the model could "
          "have produced the rule unaided.** (a) A minimal pair: two `billing_form` "
          "variants with byte-identical fields, labels, instructions and prefilled values, "
          "differing only in the rule's semantic direction. With the fields named "
          "(diamonds, opacity 0) both arms are at ceiling on both models; with the failure "
          "reduced to `\"Error.\"` the pair crosses "
          f"({kn(av['minimal_pair']['grok/original/op9'])} vs "
          f"{kn(av['minimal_pair']['grok/counterfactual/op9'])} on grok-4.3, "
          f"p = {av['minimal_pair_fisher']['grok/op9']:.1e}; "
          f"{kn(av['minimal_pair']['deepseek/original/op9'])} vs "
          f"{kn(av['minimal_pair']['deepseek/counterfactual/op9'])} on DeepSeek-V4-Flash, "
          f"p = {av['minimal_pair_fisher']['deepseek/op9']:.1e}). (b) A blind generation "
          "probe, shown the form and the task but no failure, reproduces the solve "
          "ordering across environments. Note that the probe's saved output does not "
          "record its model; the script's default is grok-4.3, which is the model whose "
          "solve rates are plotted beside it.", ""]

    pl = d["plausibility"]
    L += ["## Figure 3 — the refuted control (`fig3_plausibility.pdf`)", "",
          "**Reported as a negative control, never as the mechanism.** Blind raters scored "
          "each rule's plausibility 1–7. The predicted ordering did not hold "
          f"(`ordering_held = {pl['ordering_held']}`): raters place `vehicle_form` above "
          "`billing_form`, the reverse of their solve rates. The invented control anchors "
          "(dashed) pin both ends of the scale, so a compressed-range explanation is "
          "closed off. Recognition of a rule as plausible is not what predicts recovery; "
          "unaided generation of it (Figure 2b) is. Error bars are ±1 s.d.", ""]

    rc = d["rulecount"]
    L += ["## Figure 4 — rule count (`fig4_rulecount.pdf`)", "",
          "**The cost is a step, not a dose, and it replicates.** (a) `billing_form` solve "
          "rate against the number of fields the repair must clear. The prediction this "
          "series was built to test — that cost scales with the number of fields — is "
          "falsified: 1, 2 and 3 fields are all at ceiling and only the 4th costs "
          "anything, and only when the failure names nothing. The operative variable is "
          "not field count but whether the repair needs a second submit-and-observe cycle, "
          "which is the only moment the environment can mislead by omission. (b) The same "
          "crossed interaction in two environments: "
          f"{kn(rc['billing_series']['1rule/op9'])} → {kn(rc['billing_series']['2rule/op9'])} "
          f"in `billing_form` (p = {rc['billing_fisher_1rule_vs_2rule'][9]:.1e}) and "
          f"{kn(rc['vehicle']['1rule/op9'])} → {kn(rc['vehicle']['2rule/op9'])} in "
          f"`vehicle_form` (p = {rc['vehicle_fisher_1rule_vs_2rule'][9]:.1e}), with no "
          "difference in either at opacity 0 (diamonds).", ""]

    me = d["mechanism"]
    g = me["arms"]["2 rules grok"]
    ds = me["arms"]["2 rules deepseek"]
    cf = me["arms"]["counterfactual grok"]
    am = me["across_models"]
    inc = me["reversion_incidence"]
    ch = me["reverting_predicts_failure"]
    L += ["## Figure 5 — the causal test (`fig5_mechanism.pdf`)", "",
          "**The intervention is specific to invisibility, and it holds across both "
          "models.** (a) Appending `(N issues remaining)` adds progress information and no "
          "identity information; the opacity rung is unchanged. Stratified across models "
          f"(Cochran–Mantel–Haenszel) it improves recovery, χ² = {am['cmh_chi2']:.2f}, "
          f"**p = {am['cmh_p']:.4f}**, n = 244; the per-model odds ratios are "
          f"{am['odds_ratios']['grok']['or']:.2f} "
          f"[{am['odds_ratios']['grok']['lo']:.2f}, {am['odds_ratios']['grok']['hi']:.2f}] and "
          f"{am['odds_ratios']['deepseek']['or']:.2f} "
          f"[{am['odds_ratios']['deepseek']['lo']:.2f}, "
          f"{am['odds_ratios']['deepseek']['hi']:.2f}], which are not distinguishable "
          f"(z = {am['homogeneity_z']:.2f}, p = {am['homogeneity_p']:.2f}). The per-model "
          f"brackets shown are the breakdown: {kn(g['plain'])} → {kn(g['count'])} on grok "
          f"(p = {g['fisher']:.4f}) and {kn(ds['plain'])} → {kn(ds['count'])} on DeepSeek "
          f"(p = {ds['fisher']:.2f}). **The DeepSeek arm has power "
          f"{am['deepseek_power_at_run_n']:.2f} to detect the effect it observed**, so its "
          "null is uninformative rather than contradictory; the across-model claim rests on "
          "the stratified test, not on counting significant arms. On an arm limited by a "
          "different cause — the counterfactual rule, which the model cannot generate at "
          f"all — the same intervention does nothing ({kn(cf['plain'])} → {kn(cf['count'])}, "
          f"p = {cf['fisher']:.2f}), a predicted null. (b) The behavioural signature the "
          "mechanism names, on both models: episodes that undid a correct edit, "
          f"{inc['grok/2rule']['k']}/{inc['grok/2rule']['n']} → "
          f"{inc['grok/2rule_count']['k']}/{inc['grok/2rule_count']['n']} on grok "
          f"(mean reversions {inc['grok/2rule']['mean']:.2f} → "
          f"{inc['grok/2rule_count']['mean']:.2f}) and "
          f"{inc['deepseek/2rule']['k']}/{inc['deepseek/2rule']['n']} → "
          f"{inc['deepseek/2rule_count']['k']}/{inc['deepseek/2rule_count']['n']} on DeepSeek "
          f"(mean {inc['deepseek/2rule']['mean']:.2f} → "
          f"{inc['deepseek/2rule_count']['mean']:.2f}). DeepSeek reverts about a third as "
          "often to begin with, which is consistent with its smaller solve-rate effect — "
          "less of the target behaviour leaves the intervention less to prevent — though "
          "two models is two points and no dose relationship is tested. Closing the chain: "
          "in the plain arm, episodes that reverted solved "
          f"{kn(ch['grok']['reverted'])} against {kn(ch['grok']['never_reverted'])} for those "
          f"that did not (grok, p = {ch['grok']['fisher']:.0e}; DeepSeek "
          f"{kn(ch['deepseek']['reverted'])} against "
          f"{kn(ch['deepseek']['never_reverted'])}, p = {ch['deepseek']['fisher']:.3f}). Part "
          "of that gap is mechanical — undoing the answer and not redoing it fails by "
          "construction — so what carries weight is how often it happens and that the count "
          "reduces it; the 24-step budget arm rules out step exhaustion as the cause.", ""]
    return "\n".join(L) + "\n"


FIGURES = {"schematic": fig_schematic, "ladder": fig_ladder, "availability": fig_availability,
           "plausibility": fig_plausibility, "rulecount": fig_rulecount,
           "mechanism": fig_mechanism}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", choices=sorted(FIGURES), default=sorted(FIGURES))
    ap.add_argument("--check", action="store_true", help="compute and dump numbers, render nothing")
    args = ap.parse_args()
    use_paper_style()
    OUT.mkdir(exist_ok=True)
    for name in args.only:
        fig, stem = FIGURES[name]()
        if args.check:
            plt.close(fig)
            print(f"  computed {name}")
            continue
        for p in save(fig, stem):
            print(f"  wrote {p}")
    dst = OUT / "figure_data.json"
    merged = json.loads(dst.read_text()) if dst.exists() else {}
    merged.update(REC)
    dst.write_text(json.dumps(merged, indent=2, sort_keys=True, default=str) + "\n")
    print(f"  wrote {dst}")
    if set(args.only) == set(FIGURES):
        (OUT / "CAPTIONS.md").write_text(captions())
        print(f"  wrote {OUT}/CAPTIONS.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
