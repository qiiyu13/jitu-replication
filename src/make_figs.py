"""Figures for the manuscript: pipeline diagram and accuracy by catalog."""
import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({"font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"], "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
INK, SUB = "#0b0b0b", "#52514e"
S = json.load(open("results/summary_test.json"))["cells"]
SYS = [("jev", "Jev 1.14", "#2a78d6", "o"), ("clef", "Clef", "#eb6834", "s"), ("msd", "MS Decision-1", "#1baf7a", "^"), ("haiku55", "Haiku 5.5", "#eda100", "D"), ("gpt4omini", "GPT-4o mini", "#e87ba4", "v"), ("gemini31fl", "Gemini 3.1 FL", "#008300", "P")]
fig, ax = plt.subplots(1, 2, figsize=(6.3, 2.9), sharey=True)
for a, (fam, t) in zip(ax, (("distinct", "Distinct metrics"), ("lookalike", "Look-alike metrics"))):
    for k, lab, c, m in SYS:
        y = [S[f"{k}|{fam}-{n}"]["nogate"]["acc"] * 100 for n in (16, 32, 48)]
        a.plot([16, 32, 48], y, color=c, marker=m, ms=5, lw=1.8, label=lab)
    a.set_title(t, fontsize=9.5, color=INK, loc="left"); a.set_xticks([16, 32, 48]); a.set_xlabel("Catalog size (metrics)", color=SUB)
    a.set_ylim(30, 100); a.grid(axis="y", color="#e4e3df", lw=.6); a.tick_params(colors=SUB, length=0)
    for s in a.spines.values(): s.set_color("#c9c8c2")
ax[0].set_ylabel("Accuracy without gate (%)", color=SUB)
h, l = ax[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=6, frameon=False, fontsize=7.6, columnspacing=1, handletextpad=.4)
fig.tight_layout(rect=(0, .08, 1, 1)); fig.savefig("results/fig_accuracy.png", dpi=300); plt.close(fig)
fig, a = plt.subplots(figsize=(6.3, 2.0)); a.axis("off"); a.set_xlim(-1, 101); a.set_ylim(0, 30)
GREY, BLUE = "#f1f0ec", "#cde2fb"; kw = dict(arrowstyle="-|>", color=SUB, lw=.9, mutation_scale=8, shrinkA=0, shrinkB=0)
def box(t, x, y, w, h, c=GREY):
    a.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=1", fc=c, ec="#8a8983", lw=.7, clip_on=False)); a.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=7.8, color=INK)
B = [("Question\n(ID or EN)", GREY), ("Rules: dates,\nentities, k", GREY), ("Scope gate", GREY), ("Shortlist\n≤ 20 metrics", GREY), ("Router fills\nmetric, op, dim", BLUE), ("Confidence\n≥ τ?", BLUE)]
W, G = 14, 2.6; X = [i * (W + G) for i in range(6)]
for (t, c), x in zip(B, X): box(t, x, 19, W, 9, c)
for x in X[:-1]: a.annotate("", xy=(x + W + G - .5, 23.5), xytext=(x + W + .5, 23.5), arrowprops=kw)
box("Deny", X[2], 2, W, 9); box("Recipe runs SQL\nwith scope filter", 60, 2, 20, 9); box("Abstain", 87.5, 2, 12, 9)
a.annotate("", xy=(X[2] + W / 2, 11.5), xytext=(X[2] + W / 2, 18.5), arrowprops=kw); a.text(X[2] + W / 2 + 1, 15, "out of scope", fontsize=6.8, color=SUB, va="center")
a.annotate("", xy=(93.5, 11.5), xytext=(93.5, 18.5), arrowprops=kw); a.text(94.5, 15, "no", fontsize=6.8, color=SUB, va="center")
a.annotate("", xy=(80.5, 6.5), xytext=(85.5, 18.5), arrowprops=dict(kw, connectionstyle="angle,angleA=90,angleB=0,rad=0")); a.text(84.5, 15, "yes", fontsize=6.8, color=SUB, va="center", ha="right")
fig.savefig("results/fig_pipeline.png", dpi=300, bbox_inches="tight", pad_inches=.05); plt.close(fig)
