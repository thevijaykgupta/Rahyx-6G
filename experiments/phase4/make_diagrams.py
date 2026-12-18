"""Phase 4: schematic figures (architecture, experimental workflow). Pure drawing; no data."""
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
FIG = "results/phase4/figures"; os.makedirs(FIG, exist_ok=True)
def box(ax, x, y, w, h, t, fc="#eef3fa", fs=7.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec="#345", lw=1))
    ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=fs)
def arrow(ax, a, b): ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->", lw=1.1, color="#345"))
# Fig 1 architecture
fig, ax = plt.subplots(figsize=(7.4, 4.2)); ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")
box(ax, .2, 4.6, 2.6, 1.1, "Scenario generator\n16-node grid, Gilbert-Elliott links,\nmalicious/failed/congested nodes", "#f4f4f4")
box(ax, .2, 2.9, 2.6, 1.2, "Optional PHY coupling\n(THz/MIMO/RIS, mobility)\nper-link SNR -> loss, rate", "#fdf0e6")
box(ax, .2, 1.1, 2.6, 1.3, "Slicing layer\nURLLC / mMTC (8 devices)\nslice-aware vs agnostic", "#f4f4f4")
box(ax, 3.5, 3.0, 3.0, 2.7, "Controller (policy.decide)\n\nD: shortest/trust path +\n adaptive reliability option\nJoint: K=3 simple paths x\n options {size, FEC k, ARQ, dual path},\n argmin expected bytes s.t.\n P(deliv)>=target, E[lat]<=deadline", "#e8f4ea", 7)
box(ax, 3.5, .9, 3.0, 1.6, "Observations\nlink counters (per-window),\nBeta trust posterior per relay,\nfeedback bytes", "#eef3fa")
box(ax, 7.2, 3.6, 2.6, 1.6, "Transfer engine (sim.py)\ndiscrete-event: packets, FEC,\nARQ rounds, dual path,\nrelay drop behaviour", "#eef3fa")
box(ax, 7.2, 1.3, 2.6, 1.6, "Metrics (Transfer3)\ndelivery, energy/offered msg,\nlatency | delivered, retx,\nresidual & copy loss, exposure", "#fff8dc")
for a, b in (((2.8, 5.1), (3.5, 4.9)), ((2.8, 3.5), (3.5, 4.0)), ((2.8, 1.75), (3.5, 3.3)), ((6.5, 4.6), (7.2, 4.6)), ((8.5, 3.6), (8.5, 2.9)), ((7.2, 2.0), (6.5, 1.7)), ((5.0, 2.5), (5.0, 3.0))): arrow(ax, a, b)
ax.set_title("Fig. 1. Software architecture of the simulation framework (software only; not a standards-compliant or hardware-validated 6G stack)", fontsize=7.5)
fig.tight_layout(); fig.savefig(f"{FIG}/fig1_architecture.png", dpi=300); fig.savefig(f"{FIG}/fig1_architecture.pdf"); plt.close(fig)
# Fig 2 workflow
fig, ax = plt.subplots(figsize=(7.4, 3.9)); ax.set_xlim(0, 10); ax.set_ylim(0, 5.4); ax.axis("off")
st = [(.1, "Phase 2\n(seeds 0-29, 100-109)\nfirst evaluation;\nloss_rate later found invalid", "#f4f4f4"),
      (2.1, "Audit (Phase 3)\ncorrected metrics,\nre-derived from event\ncounters; history kept", "#fdf0e6"),
      (4.1, "Exploration / selection\nseeds 400-419 diagnostics,\n1000-1029 variants;\nmean-trust variant chosen\nPOST HOC", "#fff8dc"),
      (6.1, "Confirmation\nseeds 2000-2029\n(new, unused seeds);\nV6 / V7 / PHY rerun", "#e8f4ea"),
      (8.1, "Phase 4 synthesis\nrecomputed numbers,\nfigures, claim matrix;\nno new experiments\nexcept decision timing", "#eef3fa")]
for x, t, c in st: box(ax, x, 2.6, 1.8, 2.0, t, c, 6.6)
for i in range(4): arrow(ax, (st[i][0] + 1.8, 3.6), (st[i + 1][0], 3.6))
box(ax, 2.1, .4, 3.7, 1.4, "Selection bias controls: disjoint seed ranges;\nconfirmation uses a fixed rule (V6, V7);\nselected variant reported as post hoc;\ndiagnostic sweeps not used to select", "#fff", 6.8)
box(ax, 6.1, .4, 3.7, 1.4, "Excluded as evidence: v2_phy (failed:\nKeyError; valid D rows duplicate v2_phy_b);\nPhase 2 loss_rate; U-full (dropped);\nsingle-run or unreplicated results", "#fff", 6.8)
ax.set_title("Fig. 2. Experimental workflow and evidence separation", fontsize=8)
fig.tight_layout(); fig.savefig(f"{FIG}/fig2_workflow.png", dpi=300); fig.savefig(f"{FIG}/fig2_workflow.pdf"); plt.close(fig)
print("ok")
