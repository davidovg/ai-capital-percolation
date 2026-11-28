# -*- coding: utf-8 -*-
"""AI-FEUER VIDEO: the forest, how dry it is, and what burns.
Two scenarios from the threshold-cascade model, animated:
  S1 demand shock (s=0.5)      -> ORCL burns, cascade halts   (2% of value)
  S2 refinancing crystallises  -> CRWV, then the $105bn guarantee
                                  pulls NVDA in                (29% of value)
Right panel: network equity index vs IG credit spread, with the stylised
NASDAQ 2000-02 path as a ghost reference.
Renders frames -> MP4 + GIF. Style follows make_feuer_video.py (Bund paper).
"""
import os, shutil, importlib.util
import numpy as np, pandas as pd, networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe

BASE = "/home/claude/aicap"
FR = "/tmp/frames_ai"
shutil.rmtree(FR, ignore_errors=True); os.makedirs(FR, exist_ok=True)

BG, PANEL = "#04222e", "#062c3a"
TAN, TEAL, SAGE, RUST = "#AF9673", "#4FA3B8", "#93C1B4", "#C86A38"
GRAU, WHITE, FLASH, EMBER = "#8fa3aa", "#eef4f6", "#ffd9a8", "#ff5a2b"
CHAR = "#3a3f42"
plt.rcParams.update({"font.family": "DejaVu Sans"})
rng = np.random.default_rng(7)

SLOW = 1.8                       # 26s storyboard -> ~47s film
FPS, T_END = 24, 26.0 * SLOW
N_FR = int(FPS * T_END)

# ---------- model ----------
spec = importlib.util.spec_from_file_location("m", f"{BASE}/ai_capital_percolation.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
os.chdir(BASE)
N, E = m.load(); F, X, W, K = m.build_matrices(N, E)
ocf = N["ocf_bn"].astype(float); cap = N["capinv_bn"].astype(float)
dry = ((cap - ocf) / cap.where(cap > 0, np.nan)).clip(0, 1).fillna((ocf < 0).astype(float))

G = nx.from_pandas_adjacency(F.clip(lower=0), create_using=nx.DiGraph)
pos = nx.spring_layout(G, seed=11, k=1.1, weight="weight")
val = N["value_bn"].astype(float)
size = 250 + 3800 * (val / val.max())

def dry_color(d):     # wet sage/teal -> dry tan -> rust
    a = float(d)
    if a < 0.5:
        t = a / 0.5
        c1, c2 = np.array([0x93, 0xC1, 0xB4]), np.array([0xAF, 0x96, 0x73])
    else:
        t = (a - 0.5) / 0.5
        c1, c2 = np.array([0xAF, 0x96, 0x73]), np.array([0xC8, 0x6A, 0x38])
    c = (c1 + t * (c2 - c1)).astype(int)
    return "#%02x%02x%02x" % tuple(c)

NODE_BASE = {nd: dry_color(dry[nd]) for nd in G.nodes}

# ---------- keyframes (seconds) ----------
IGNITE = {"OPENAI": 4.0, "ANTHROPIC": 4.3, "XAI": 4.6,   # smolder, never burn out
          "ORCL": 6.0, "CRWV": 12.5, "NVDA": 16.0}
BURNED = {"ORCL": 8.5, "CRWV": 14.5, "NVDA": 19.0}
SMOLDER = {"OPENAI", "ANTHROPIC", "XAI"}

SPARKS = [  # (edge from, to, t0, t1, survives)
    ("OPENAI", "ORCL", 4.6, 6.0, True),
    ("OPENAI", "MSFT", 5.0, 6.4, False),
    ("OPENAI", "AMZN", 5.2, 6.6, False),
    ("XAI",    "ORCL", 4.9, 6.1, True),
    ("ORCL",   "NVDA", 6.4, 7.6, False),          # dies in scenario 1
    ("ORCL",   "PRIVCRED", 6.6, 7.8, False),
    ("OPENAI", "CRWV", 11.6, 12.5, True),          # scenario 2
    ("CRWV",   "NVDA", 14.6, 16.0, True),
    ("OPENAI", "NVDA", 14.2, 16.0, True),          # the guarantee called
]
GUAR_T = (13.8, 16.2)                              # guarantee edge pulse window

def scene(t):
    if t < 3.5:  return 0
    if t < 11.0: return 1
    if t < 20.0: return 2
    return 3

CAPTION = {
    0: ("THE FOREST, AND HOW DRY IT IS",
        "node colour = dryness: uncovered share of capex + fixed charges"),
    1: ("SCENARIO 1  \u00b7  DEMAND SHOCK (s = 0.5)",
        "the cascade halts at well-capitalised balance sheets \u2014 2% of value burns"),
    2: ("SCENARIO 2  \u00b7  REFINANCING WINDOW: 3 YEARS OF COMMITMENTS CRYSTALLISE",
        "the $105bn guarantee is called \u2014 the fire reaches the hub \u00b7 29% of value"),
    3: ("AN EQUITY EVENT, NOT A CREDIT CASCADE",
        "\u2014 unless the commitments crystallise"),
}

# ---------- right-panel series ----------
tt = np.linspace(0, T_END, N_FR)
tau = tt / SLOW                  # model time used by all scene logic
def smooth(t, t0, t1, a, b):
    if t <= t0: return a
    if t >= t1: return b
    u = (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
    return a + u * (b - a)

eq_path, cr_path = [], []
noise = rng.standard_normal(N_FR).cumsum() * 0.12
for i, t in enumerate(tau):
    if t < 11.5:
        e = smooth(t, 4.0, 9.0, 100.0, 82.0)      # sector equity event
    else:
        e = smooth(t, 11.5, 19.5, 82.0, 45.0)     # crystallisation crash
    eq_path.append(e + noise[i] * (t > 3.5))
    if t < 12.5:
        c = smooth(t, 5.5, 9.0, 60.0, 90.0)       # +30bp: ORCL episode
    else:
        c = smooth(t, 12.5, 19.5, 90.0, 300.0)
    cr_path.append(c)
eq_path, cr_path = np.array(eq_path), np.array(cr_path)

# stylised NASDAQ Mar-2000 -> Oct-2002, normalised peak = 100
NASDAQ = np.array([100, 86, 81, 90, 92, 95, 87, 76, 65, 55, 60, 52, 45, 41, 47,
                   50, 42, 38, 33, 29, 33, 35, 31, 27, 24, 22, 24, 23, 22], float)
nx_t = np.linspace(0, 26.0, len(NASDAQ))

# ---------- particles ----------
particles = []   # each: [x, y, vx, vy, age, life]
def spawn(x, y, n=3):
    for _ in range(n):
        particles.append([x + rng.normal(0, .012), y + rng.normal(0, .012),
                          rng.normal(0, .0015), .004 + rng.random() * .004,
                          0, 14 + rng.integers(0, 14)])

def step_particles():
    for p in particles:
        p[0] += p[2] + rng.normal(0, .0008); p[1] += p[3]; p[4] += 1
    particles[:] = [p for p in particles if p[4] < p[5]]

# ---------- render ----------
LBL_OFF = {"OPENAI": (0, .10), "NVDA": (0, 0), "MSFT": (.07, .05), "ORCL": (0, .10),
           "AMZN": (0, .09), "GOOGL": (0, .09), "META": (0, .09), "AMD": (0, .08),
           "CRWV": (0, .09), "NEBIUS": (0, .08), "ANTHROPIC": (0, -.11),
           "XAI": (0, .08), "SOFTBANK": (0, .08), "PRIVCRED": (0, -.10)}

for fi, t in enumerate(tau):
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    fig.patch.set_facecolor(BG)
    axN = fig.add_axes([0.015, 0.10, 0.60, 0.80]); axN.set_facecolor(BG); axN.axis("off")
    axP = fig.add_axes([0.665, 0.14, 0.30, 0.68]); axP.set_facecolor(PANEL)
    sc = scene(t)

    # --- edges ---
    for u, v in G.edges:
        x0, y0 = pos[u]; x1, y1 = pos[v]
        axN.plot([x0, x1], [y0, y1], c=GRAU, alpha=.16,
                 lw=.5 + 2.5 * G[u][v]["weight"] / F.values.max(), zorder=1)
    # guarantee edge pulse
    if GUAR_T[0] <= t <= GUAR_T[1]:
        x0, y0 = pos["NVDA"]; x1, y1 = pos["OPENAI"]
        pulse = .5 + .5 * np.sin(2 * np.pi * 3 * t * SLOW)
        axN.plot([x0, x1], [y0, y1], c=EMBER, alpha=.35 + .45 * pulse, lw=4.5, zorder=2)
        axN.text((x0 + x1) / 2, (y0 + y1) / 2 - .07, "$105bn guarantee",
                 color=FLASH, fontsize=10, ha="center", zorder=6,
                 path_effects=[pe.withStroke(linewidth=3, foreground=BG)])

    # --- travelling sparks ---
    for u, v, t0, t1, ok in SPARKS:
        if t0 <= t <= t1 + (0 if ok else .5):
            u_ = min(1.0, (t - t0) / (t1 - t0))
            x = pos[u][0] + u_ * (pos[v][0] - pos[u][0])
            y = pos[u][1] + u_ * (pos[v][1] - pos[u][1])
            fade = 1.0 if (ok or t <= t1) else max(0, 1 - (t - t1) / .5)
            axN.scatter([x], [y], s=70 * fade, c=FLASH, zorder=5, alpha=.95 * fade)
            axN.scatter([x], [y], s=240 * fade, c=EMBER, zorder=4, alpha=.3 * fade)
            if not ok and t > t1:
                axN.text(x, y + .05, "\u2715", color=GRAU, fontsize=11,
                         ha="center", alpha=fade, zorder=5)

    # --- nodes ---
    for nd in G.nodes:
        x, y = pos[nd]
        ig, bd = IGNITE.get(nd, 1e9), BURNED.get(nd, 1e9)
        if t >= bd:                                     # burned out
            col, glow = CHAR, max(0, 1 - (t - bd) / 2)
            axN.scatter([x], [y], s=size[nd], c=col, zorder=3,
                        edgecolor=EMBER if glow > 0 else "#222",
                        linewidths=1.5 * glow + .3, alpha=.95)
        elif t >= ig:                                   # burning / smouldering
            fl = .5 + .5 * np.sin(2 * np.pi * (2.5 * t * SLOW + hash(nd) % 7))
            full = nd not in SMOLDER
            axN.scatter([x], [y], s=size[nd] * (1.35 + .2 * fl), c=EMBER,
                        alpha=(.35 if not full else .55) + .2 * fl, zorder=2)
            axN.scatter([x], [y], s=size[nd], c=RUST if full else NODE_BASE[nd],
                        zorder=3, edgecolor=FLASH, linewidths=1.2, alpha=.95)
            spawn(x, y, 3 if full else 1)
        else:                                           # healthy, coloured by dryness
            axN.scatter([x], [y], s=size[nd], c=NODE_BASE[nd], zorder=3,
                        edgecolor="#0b3340", linewidths=.6, alpha=.95)
        dx, dy = LBL_OFF.get(nd, (0, .09))
        axN.text(x + dx, y + dy, nd, color=WHITE, fontsize=8.5, ha="center",
                 fontweight="bold", zorder=6,
                 path_effects=[pe.withStroke(linewidth=2.5, foreground=BG)])

    step_particles()
    if particles:
        P = np.array(particles)
        a = 1 - P[:, 4] / P[:, 5]
        axN.scatter(P[:, 0], P[:, 1], s=6 + 14 * a, c=FLASH, alpha=.0 + .8 * a, zorder=4)
    axN.set_xlim(-1.35, 1.35); axN.set_ylim(-1.25, 1.3)

    # --- right panel ---
    k = fi + 1
    axP.plot(nx_t, NASDAQ, ls="--", lw=1.2, c=GRAU, alpha=.55)
    axP.text(26.0 * .40, 26, "NASDAQ 2000\u201302 (stylised): \u221278%",
             color=GRAU, fontsize=8.5)
    axP.plot(tau[:k], eq_path[:k], c=SAGE, lw=2.4)
    axP.text(0.4, 104, "network equity index", color=SAGE, fontsize=10, fontweight="bold")
    ax2 = axP.twinx(); ax2.set_facecolor("none")
    ax2.plot(tau[:k], cr_path[:k], c=TEAL, lw=1.8)
    ax2.set_ylim(0, 900); ax2.set_yticks([0, 300, 600, 900])
    ax2.tick_params(colors=TEAL, labelsize=8)
    axP.text(0.4, 13, "IG AI credit spread (bp, right)", color=TEAL, fontsize=9)
    axP.set_xlim(0, 26.0); axP.set_ylim(0, 115)
    axP.tick_params(colors=GRAU, labelsize=8)
    for s_ in axP.spines.values(): s_.set_color("#0b3340")
    for s_ in ax2.spines.values(): s_.set_color("#0b3340")
    axP.set_xticks([])

    # --- captions ---
    kick, sub = CAPTION[sc]
    fig.text(0.02, 0.945, kick, color=EMBER if sc in (2, 3) else FLASH,
             fontsize=15, fontweight="bold")
    fig.text(0.02, 0.905, sub, color=WHITE, fontsize=11.5)
    if sc == 3:
        fig.patches.append(plt.Rectangle((0, 0), 1, 1, transform=fig.transFigure,
                                         color=BG, alpha=min(.55, (t - 20) / 3)))
        fig.text(0.5, 0.52, "An equity event,\nnot a credit cascade.",
                 color=WHITE, fontsize=30, fontweight="bold", ha="center")
        fig.text(0.5, 0.40, "\u2014 unless the commitments crystallise \u2014",
                 color=FLASH, fontsize=15, ha="center")
    fig.text(0.98, 0.02, "Percolation in the AI Capital Stack \u00b7 VSIM'26",
             color=GRAU, fontsize=8, ha="right")

    fig.savefig(f"{FR}/f{fi:04d}.png", facecolor=BG)
    plt.close(fig)
    if fi % 100 == 0:
        print(f"frame {fi}/{N_FR}")

print("frames done")
