"""Risk-coverage curves on the calibration split, for choosing a threshold without touching test data."""
import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"], "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
E = json.load(open("results/extensions.json"))["tradeoff"]
SYS = [("jev", "Jev 1.14", "#2a78d6"), ("clef", "Clef", "#eb6834"), ("msd", "MS Decision-1", "#1baf7a"), ("haiku55", "Haiku 5.5", "#eda100")]
fig, a = plt.subplots(figsize=(6.3, 3))
for k, lab, c in SYS:
    C = [x for x in E[k]["curve"] if x[1] >= .05]
    a.plot([x[1] * 100 for x in C], [x[2] * 100 for x in C], color=c, lw=1.8, label=lab)
a.axhline(5, color="#52514e", lw=.8, ls="--"); a.text(1, 5.3, "5% target", fontsize=8, color="#52514e")
a.set_xlabel("Coverage on calibration (%)", color="#52514e"); a.set_ylabel("Confident-wrong rate (%)", color="#52514e")
a.set_xlim(0, 85); a.set_ylim(0, 16); a.grid(axis="y", color="#e4e3df", lw=.6); a.tick_params(colors="#52514e", length=0)
a.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(.5, 1.13), fontsize=8)
fig.tight_layout(); fig.savefig("results/fig_tradeoff.png", dpi=300)
