"""Figure: REGISTERED-PREDICTIONS section 16 on the RTX 5060 Ti, each workload's optimum per arm.

One session, factory-floor curve (P5) -> lifted-floor curve (P4) -> edit above the floor (P2) ->
P5 again. Left: each workload's efficiency-optimal target on the opening P5 suite against P4.
Right: the opening P5 suite against P2, the control; its changed count is against the opening P5
suite, the same comparison as the P5 repeat count printed beside it. Optima come from
analysis/score_session16.py, the registered scorer, on the committed sweeps.

Encoding, the same in both panels (rewritten 2026-10-21 after Raymond found the first version
confusing: colour meant "changed" on one side and "control" on the other, and the line widths were
unexplained): blue lines moved up, orange moved down, grey did not move. Lines that coincide are
drawn once, thicker, with their workload count beside them. The dotted line is the predicted median.

Usage: python analysis/figures/fig_session16.py
"""
from collections import Counter

from matplotlib.lines import Line2D

from common import BLUE, FULL_IN, INK, INK_2, INK_3, ORANGE, REPO, plt, save, style
from score_session16 import score

SESSION = REPO / "data" / "frequency-sweeps" / "5060ti-session16-20261006"


def colour_of(y0, y1):
    return BLUE if y1 > y0 else ORANGE if y1 < y0 else INK_3


def panel(ax, before, after, left_label, right_label, title, predicted):
    pairs = Counter((before[w], after[w]) for w in before)
    for (y0, y1), n in sorted(pairs.items()):
        ax.plot([0, 1], [y0, y1], color=colour_of(y0, y1), linewidth=0.9 + 0.8 * (n - 1),
                marker="o", markersize=3.2, solid_capstyle="round", zorder=3 if y0 != y1 else 2)
        if n > 1:
            # The count sits just beyond the right-hand end, where the line finishes, so it cannot
            # be read as belonging to a crossing line.
            ax.annotate(f"{n} workloads", (1, y1), xytext=(8, 0), textcoords="offset points",
                        ha="left", va="center", fontsize=6.4, color=INK, zorder=5)
    # Drawn across the data only, so it stops before the count labels to the right of the panel.
    ax.plot([-0.45, 1], [predicted, predicted], color=INK_2, linestyle=":", linewidth=0.9, zorder=1)
    ax.annotate(f"predicted median {predicted:g} MHz", (-0.42, predicted), xytext=(0, 3),
                textcoords="offset points", ha="left", va="bottom", fontsize=6.2, color=INK_2)
    ax.set_xticks([0, 1], [left_label, right_label])
    ax.set_xlim(-0.45, 1.55)
    ax.set_title(title, fontsize=7.0, color=INK, loc="left")


def main():
    style()
    r = score(SESSION)
    p5, p4, p2 = r["optima"]["p5a"], r["optima"]["p4"], r["optima"]["p2"]
    changed_vs_p5a = sum(1 for w in p5 if p2[w] != p5[w])
    repeat_changed = len(r["p5_repeat_changed"])
    fig, axes = plt.subplots(1, 2, figsize=(FULL_IN * 0.85, 3.2), sharey=True,
                             gridspec_kw={"wspace": 0.22})
    for t in r["targets"]:
        if 1300 <= t <= 2700:
            for ax in axes:
                ax.axhline(t, color="#eeeeea", linewidth=0.6, zorder=0)
    panel(axes[0], p5, p4, "factory-floor\ncurve (P5)", "floor raised\n+465 MHz (P4)",
          "(a) Raise the low-voltage floor\n"
          f"median {r['medians']['p5a']:g} → {r['medians']['p4']:g} MHz, as predicted\n"
          f"{len(r['p4_above'])} of 12 workloads moved up", 2010)
    panel(axes[1], p5, p2, "factory-floor\ncurve (P5)", "edited above\nthe floor (P2)",
          "(b) Control: edit only above the floor\n"
          f"median stayed at {r['medians']['p2']:g} MHz, as predicted\n"
          f"{changed_vs_p5a} of 12 changed; two identical runs differ at {repeat_changed}", 1545)
    axes[0].set_ylabel("best-efficiency clock (MHz)")
    axes[0].set_ylim(1300, 2700)
    handles = [Line2D([], [], color=BLUE, marker="o", markersize=3.2, label="moved up"),
               Line2D([], [], color=ORANGE, marker="o", markersize=3.2, label="moved down"),
               Line2D([], [], color=INK_3, marker="o", markersize=3.2, label="did not move"),
               Line2D([], [], color=INK_2, linestyle=":", label="predicted median"),
               Line2D([], [], color=INK_3, linewidth=4, label="thicker line: several workloads, count beside it")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.06), ncol=5, fontsize=6.2,
               handlelength=1.6, columnspacing=1.0)
    print(f"medians {r['medians']}; above {len(r['p4_above'])}; P2 changed vs opening P5 "
          f"{changed_vs_p5a}; vs both P5 suites {len(r['p2_moved'])}; "
          f"P5 repeat changed {repeat_changed}")
    save(fig, "fig_session16")


if __name__ == "__main__":
    main()
