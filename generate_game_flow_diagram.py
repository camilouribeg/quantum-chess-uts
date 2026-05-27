#!/usr/bin/env python3
"""
Quantum Chess — Game Flow Diagram Generator  (v2 — redesigned)
Run:   python generate_game_flow_diagram.py
Output: report/project_plan/media/game_flow_diagram.png
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch
import matplotlib.patheffects as pe
import numpy as np

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "report", "project_plan", "media",
)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Palette ──────────────────────────────────────────────────────────────────
BG           = "#F0F4F8"
CARD         = "#FFFFFF"
SHADOW_CLR   = "#B8C8D8"

UTS_BLUE     = "#003088"
UTS_LIGHT    = "#DCE8F6"

CL_DARK      = "#37474F"   # classical — blue-gray dark
CL_LIGHT     = "#ECEFF1"   # classical — light

QA_DARK      = "#0D47A1"   # quantum action — deep blue
QA_LIGHT     = "#E3F2FD"   # quantum action — light

QASM_BG      = "#003088"   # QASM generation box
QASM_EDGE    = "#001a55"

QK_DARK      = "#BF360C"   # Quokka — deep orange
QK_LIGHT     = "#FBE9E7"   # Quokka — light

DEC_FILL     = "#FFF9C4"   # decision diamond fill
DEC_EDGE     = "#F9A825"   # decision diamond border

WIN_BG       = "#1B5E20"
ERR_BG       = "#B71C1C"
BOARD_BG     = "#004D40"   # teal for board-update
START_BG     = "#1A6B30"   # green for start

DARK_TEXT    = "#1A1A2E"
MID_TEXT     = "#37474F"
DIM_TEXT     = "#607D8B"

FIG_W, FIG_H = 20, 28
DPI          = 150


# ── Drawing helpers ───────────────────────────────────────────────────────────

def shadow(ax, x, y, w, h, r=0.010, dy=0.005, dx=0.004):
    """Offset shadow rectangle drawn below main box."""
    p = FancyBboxPatch(
        (x - w/2 + dx, y - h/2 - dy), w, h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        linewidth=0, edgecolor="none",
        facecolor=SHADOW_CLR, zorder=1, alpha=0.55,
    )
    ax.add_patch(p)


def box(ax, x, y, w, h, text, fc=CARD, ec=UTS_BLUE, tc=DARK_TEXT,
        fs=9.5, bold=False, r=0.010, lw=1.6, zbase=3):
    """Rounded rectangle with centred multiline text."""
    shadow(ax, x, y, w, h, r)
    p = FancyBboxPatch(
        (x - w/2, y - h/2), w, h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        linewidth=lw, edgecolor=ec, facecolor=fc, zorder=zbase,
    )
    ax.add_patch(p)
    ax.text(x, y, text, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal",
            color=tc, zorder=zbase+1, multialignment="center",
            linespacing=1.35)


def pill(ax, x, y, w, h, text, fc, ec, tc, fs=8.5, bold=True):
    """Pill-shaped button (large rounding)."""
    shadow(ax, x, y, w, h, r=h*0.52, dy=0.004)
    p = FancyBboxPatch(
        (x - w/2, y - h/2), w, h,
        boxstyle=f"round,pad=0,rounding_size={h*0.50}",
        linewidth=1.8, edgecolor=ec, facecolor=fc, zorder=3,
    )
    ax.add_patch(p)
    ax.text(x, y, text, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal",
            color=tc, zorder=4, multialignment="center", linespacing=1.3)


def diamond(ax, x, y, w, h, text, fc=DEC_FILL, ec=DEC_EDGE,
            tc=DARK_TEXT, fs=9.5):
    """Diamond decision shape."""
    xs = [x, x+w/2, x, x-w/2, x]
    ys = [y+h/2, y, y-h/2, y, y+h/2]
    shadow_xs = [v+0.003 for v in xs]
    shadow_ys = [v-0.005 for v in ys]
    ax.fill(shadow_xs, shadow_ys,
            facecolor=SHADOW_CLR, alpha=0.5, zorder=1)
    ax.fill(xs, ys, facecolor=fc, edgecolor=ec, linewidth=2.0, zorder=3)
    ax.text(x, y, text, ha="center", va="center",
            fontsize=fs, fontweight="bold", color=tc, zorder=4,
            multialignment="center", linespacing=1.35)


def badge(ax, x, y, number, fc):
    """Circular step-number badge."""
    c = Circle((x, y), 0.016, color=fc, zorder=6)
    ax.add_patch(c)
    ax.text(x, y, str(number), ha="center", va="center",
            fontsize=8, fontweight="bold", color="white", zorder=7)


def v_arrow(ax, x, y1, y2, color=UTS_BLUE, lw=1.8):
    """Straight vertical arrow from (x,y1) → (x,y2)."""
    ax.annotate("", xy=(x, y2), xytext=(x, y1),
                arrowprops=dict(arrowstyle="-|>", color=color,
                                lw=lw, mutation_scale=13), zorder=2)


def h_arrow(ax, x1, x2, y, color=UTS_BLUE, lw=1.8):
    """Straight horizontal arrow from (x1,y) → (x2,y)."""
    ax.annotate("", xy=(x2, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="-|>", color=color,
                                lw=lw, mutation_scale=13), zorder=2)


def elbow(ax, x1, y1, x2, y2, color=UTS_BLUE, lw=1.8, corner="h-first"):
    """
    L-shaped connector (no arrowhead).
    corner='h-first': go horizontal then vertical.
    corner='v-first': go vertical then horizontal.
    """
    if corner == "h-first":
        ax.plot([x1, x2, x2], [y1, y1, y2], color=color, lw=lw, zorder=2)
    else:
        ax.plot([x1, x1, x2], [y1, y2, y2], color=color, lw=lw, zorder=2)


def elbow_arrow(ax, x1, y1, x2, y2, color=UTS_BLUE, lw=1.8, corner="v-first"):
    """L-shaped connector with arrowhead at end."""
    if corner == "v-first":
        ax.plot([x1, x1], [y1, y2], color=color, lw=lw, zorder=2)
        h_arrow(ax, x1, x2, y2, color=color, lw=lw)
    else:
        ax.plot([x1, x2], [y1, y1], color=color, lw=lw, zorder=2)
        v_arrow(ax, x2, y1, y2, color=color, lw=lw)


def label_on_arrow(ax, x, y, text, color, fs=8.5, offset_x=0.012, offset_y=0):
    ax.text(x + offset_x, y + offset_y, text,
            ha="left", va="center", fontsize=fs,
            fontweight="bold", color=color, zorder=5)


def section_bg(ax, x, y, w, h, fc, alpha=0.13, ec=None, r=0.015):
    """Tinted background panel for a section."""
    p = FancyBboxPatch(
        (x - w/2, y - h/2), w, h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        linewidth=1.2 if ec else 0,
        edgecolor=ec or "none",
        facecolor=fc, alpha=alpha, zorder=0,
    )
    ax.add_patch(p)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H), facecolor=BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # ── Title ─────────────────────────────────────────────────────────────────
    box(ax, 0.500, 0.972, 0.960, 0.040,
        "⬡  QUANTUM CHESS  —  Game Flow Diagram  ⬡",
        fc=UTS_BLUE, ec=UTS_BLUE, tc="white", fs=15, bold=True, r=0.006)

    # ── STEP 1: Start ─────────────────────────────────────────────────────────
    pill(ax, 0.500, 0.916, 0.300, 0.034,
         "START GAME  ·  Initialise 32 pieces  ·  Start timers",
         fc=START_BG, ec="#0D3B1A", tc="white", fs=9.5)
    v_arrow(ax, 0.500, 0.899, 0.882)

    # ── STEP 2: Player turn ───────────────────────────────────────────────────
    box(ax, 0.500, 0.876, 0.540, 0.030,
        "CURRENT PLAYER'S TURN  (White  →  Black  →  White  →  …)",
        fc=UTS_BLUE, ec=QASM_EDGE, tc="white", fs=10, bold=True, r=0.008)
    v_arrow(ax, 0.500, 0.861, 0.844)

    # ── STEP 3: Select mode ───────────────────────────────────────────────────
    box(ax, 0.500, 0.838, 0.540, 0.030,
        "SELECT MOVE MODE",
        fc=QA_LIGHT, ec=QA_DARK, tc=QA_DARK, fs=10, bold=True, r=0.008)
    v_arrow(ax, 0.500, 0.823, 0.803)

    # ── Mode buttons ─────────────────────────────────────────────────────────
    MODES = [
        (0.093, "CLASSICAL\nMOVE",     CL_LIGHT,  CL_DARK,  CL_DARK),
        (0.247, "SPLIT\nMOVE",          QA_LIGHT,  QA_DARK,  QA_DARK),
        (0.390, "MERGE\nMOVE",          QA_LIGHT,  QA_DARK,  QA_DARK),
        (0.533, "COLLAPSE /\nMEASURE",  QA_LIGHT,  QA_DARK,  QA_DARK),
        (0.676, "ENTANGLE\nPIECES",     QA_LIGHT,  QA_DARK,  QA_DARK),
        (0.820, "PANIC\nCOLLAPSE",     "#FFEBEE",  "#B71C1C","#B71C1C"),
    ]
    MB_Y = 0.776; MB_W = 0.118; MB_H = 0.044

    # Fan-out line from mode selector to mode buttons (horizontal bus at y=0.803)
    ax.plot([0.093, 0.820], [0.803, 0.803], color=QA_DARK, lw=1.5, zorder=2)
    for mx, lbl, fc, ec, tc in MODES:
        v_arrow(ax, mx, 0.803, MB_Y + MB_H/2, color=ec, lw=1.4)
        pill(ax, mx, MB_Y, MB_W, MB_H, lbl, fc=fc, ec=ec, tc=tc, fs=8)

    # ── Section backgrounds ───────────────────────────────────────────────────
    # Classical swim-lane (left)
    section_bg(ax, 0.093, 0.660, 0.155, 0.110,
               fc=CL_DARK, alpha=0.07, ec=CL_DARK, r=0.012)
    ax.text(0.093, 0.722, "CLASSICAL PATH",
            ha="center", va="center", fontsize=7.5,
            fontweight="bold", color=CL_DARK, alpha=0.60, zorder=1)

    # Quantum swim-lane (right)
    section_bg(ax, 0.560, 0.632, 0.700, 0.126,
               fc=QA_DARK, alpha=0.06, ec=QA_DARK, r=0.012)
    ax.text(0.880, 0.750, "QUANTUM PATH",
            ha="center", va="center", fontsize=7.5,
            fontweight="bold", color=QA_DARK, alpha=0.60, zorder=1)

    # ── Classical path ────────────────────────────────────────────────────────
    CL_X = 0.093
    v_arrow(ax, CL_X, MB_Y - MB_H/2, 0.702, color=CL_DARK, lw=1.5)
    box(ax, CL_X, 0.688, 0.148, 0.028,
        "Validate legal move\n(python-chess)",
        fc=CL_LIGHT, ec=CL_DARK, tc=CL_DARK, fs=8.5, r=0.008)
    v_arrow(ax, CL_X, 0.674, 0.646, color=CL_DARK, lw=1.5)
    box(ax, CL_X, 0.632, 0.148, 0.028,
        "Apply move to\nboard state",
        fc=CL_LIGHT, ec=CL_DARK, tc=CL_DARK, fs=8.5, r=0.008)
    # Classical path continues down to board-update merger
    ax.plot([CL_X, CL_X], [0.618, 0.498], color=CL_DARK, lw=1.5, zorder=2)
    h_arrow(ax, CL_X, 0.274, 0.498, color=CL_DARK, lw=1.5)

    # ── Quantum path: QASM generation ────────────────────────────────────────
    # Horizontal bus connecting quantum mode bottoms
    QM_XS = [m[0] for m in MODES[1:]]   # x positions of quantum modes
    BUS_Y = MB_Y - MB_H/2               # bottom of mode buttons
    ax.plot([min(QM_XS), max(QM_XS)], [BUS_Y, BUS_Y],
            color=QA_DARK, lw=1.6, zorder=2)

    QASM_X = 0.560; QASM_Y = 0.698
    v_arrow(ax, QASM_X, BUS_Y, QASM_Y + 0.030, color=QA_DARK)

    box(ax, QASM_X, QASM_Y, 0.650, 0.058,
        "DYNAMIC QASM GENERATION\n"
        "build_split_qasm()  ·  build_collapse_qasm()  ·  build_merge_qasm()  ·  build_entangle_qasm()\n"
        "Inputs:  piece type  ·  board distances  ·  probability map  ·  legal moves  ·  entanglement  ·  clock pressure",
        fc=QASM_BG, ec=QASM_EDGE, tc="white", fs=8.5, bold=False, r=0.010)

    v_arrow(ax, QASM_X, QASM_Y - 0.029, 0.643)

    # ── Quokka execution ──────────────────────────────────────────────────────
    QK_Y = 0.628
    box(ax, QASM_X, QK_Y, 0.500, 0.030,
        "⚛  QUOKKA EXECUTION  →  HTTP POST  /qsim/qasm  →  Returns shot histogram",
        fc=QK_LIGHT, ec=QK_DARK, tc=QK_DARK, fs=9, bold=True, r=0.008)

    v_arrow(ax, QASM_X, QK_Y - 0.015, 0.594)

    # ── Interpret result diamond ───────────────────────────────────────────────
    DIA_Y = 0.572
    diamond(ax, QASM_X, DIA_Y, 0.250, 0.043,
            "Interpret\nQuokka Result")

    # Split outcome — left
    SPLIT_X = 0.270
    ax.plot([QASM_X - 0.125, SPLIT_X], [DIA_Y, DIA_Y],
            color=QA_DARK, lw=1.6, zorder=2)
    v_arrow(ax, SPLIT_X, DIA_Y, 0.531, color=QA_DARK)
    box(ax, SPLIT_X, 0.517, 0.200, 0.028,
        "Assign branch\nprobability map",
        fc=QA_LIGHT, ec=QA_DARK, tc=QA_DARK, fs=8.5, r=0.008)
    ax.text(0.330, DIA_Y + 0.014, "SPLIT", ha="left", va="bottom",
            fontsize=8, fontweight="bold", color=QA_DARK)

    # Collapse outcome — right
    COL_X = 0.845
    ax.plot([QASM_X + 0.125, COL_X], [DIA_Y, DIA_Y],
            color=QK_DARK, lw=1.6, zorder=2)
    v_arrow(ax, COL_X, DIA_Y, 0.531, color=QK_DARK)
    box(ax, COL_X, 0.517, 0.200, 0.028,
        "Collapse to\none definite square",
        fc=QK_LIGHT, ec=QK_DARK, tc=QK_DARK, fs=8.5, r=0.008)
    ax.text(0.697, DIA_Y + 0.014, "COLLAPSE / MERGE", ha="left", va="bottom",
            fontsize=8, fontweight="bold", color=QK_DARK)

    # Both outcomes converge downward to board update
    ax.plot([SPLIT_X, SPLIT_X], [0.503, 0.498], color=QA_DARK, lw=1.6, zorder=2)
    h_arrow(ax, SPLIT_X, 0.434, 0.498, color=QA_DARK, lw=1.6)
    ax.plot([COL_X, COL_X], [0.503, 0.498], color=QK_DARK, lw=1.6, zorder=2)
    h_arrow(ax, COL_X, 0.566, 0.498, color=QK_DARK, lw=1.6)

    # ── STEP 4: Board update ──────────────────────────────────────────────────
    box(ax, 0.500, 0.492, 0.540, 0.030,
        "UPDATE BOARD  ·  Render image  ·  Log move  ·  Refresh UI",
        fc=BOARD_BG, ec="#002A24", tc="white", fs=10, bold=True, r=0.008)
    v_arrow(ax, 0.500, 0.477, 0.452)

    # ── STEP 5: Game Over? ────────────────────────────────────────────────────
    DGA_Y = 0.437
    diamond(ax, 0.500, DGA_Y, 0.240, 0.042,
            "Game\nOver?")

    # YES → Game Over
    h_arrow(ax, 0.620, 0.840, DGA_Y, color=WIN_BG)
    box(ax, 0.900, DGA_Y, 0.190, 0.048,
        "GAME OVER\nCheckmate / Stalemate\nDeclare winner",
        fc=WIN_BG, ec="#0D3B1A", tc="white", fs=9, bold=True, r=0.012)
    label_on_arrow(ax, 0.660, DGA_Y + 0.006, "Yes", WIN_BG, fs=8.5)

    # NO → continue
    v_arrow(ax, 0.500, DGA_Y - 0.021, 0.390)
    label_on_arrow(ax, 0.507, DGA_Y - 0.030, "No", MID_TEXT, fs=8.5, offset_x=0.006)

    # ── STEP 6: Switch player ─────────────────────────────────────────────────
    box(ax, 0.500, 0.384, 0.440, 0.030,
        "Deduct clock time  ·  Switch active player",
        fc=UTS_LIGHT, ec=UTS_BLUE, tc=UTS_BLUE, fs=9.5, bold=True, r=0.008)
    v_arrow(ax, 0.500, 0.369, 0.344)

    # ── STEP 7: Clock flagged? ────────────────────────────────────────────────
    CLK_Y = 0.328
    diamond(ax, 0.500, CLK_Y, 0.240, 0.042,
            "Clock\nFlagged?")

    # YES → Timeout
    h_arrow(ax, 0.620, 0.840, CLK_Y, color=ERR_BG)
    box(ax, 0.900, CLK_Y, 0.190, 0.038,
        "TIME OUT\nOpponent wins",
        fc=ERR_BG, ec="#7B0000", tc="white", fs=9, bold=True, r=0.012)
    label_on_arrow(ax, 0.660, CLK_Y + 0.006, "Yes", ERR_BG, fs=8.5)

    # NO → loop back
    v_arrow(ax, 0.500, CLK_Y - 0.021, 0.283)
    label_on_arrow(ax, 0.507, CLK_Y - 0.030, "No", MID_TEXT, fs=8.5, offset_x=0.006)

    # ── Loop-back arrow ────────────────────────────────────────────────────────
    LOOP_X = 0.042
    LOOP_BOT = 0.286          # keep loop-back well above the legend separator
    # Horizontal run at LOOP_BOT, then up the left side to turn banner
    ax.plot([0.500, LOOP_X], [LOOP_BOT, LOOP_BOT], color=UTS_BLUE, lw=1.8, zorder=2)
    ax.plot([LOOP_X, LOOP_X], [LOOP_BOT, 0.876],   color=UTS_BLUE, lw=1.8, zorder=2)
    h_arrow(ax, LOOP_X, 0.252, 0.876, color=UTS_BLUE)
    ax.text(LOOP_X - 0.022, 0.580, "NEXT\nTURN", ha="center", va="center",
            fontsize=8.5, fontweight="bold", color=UTS_BLUE, rotation=90, zorder=5)

    # ── Separator between flowchart and reference sections ────────────────────
    SEP_Y = 0.272
    ax.plot([0.040, 0.960], [SEP_Y, SEP_Y], color=SHADOW_CLR, lw=2.5, zorder=2)

    # ── LEGEND ────────────────────────────────────────────────────────────────
    # Sits clearly below the separator line (SEP_Y = 0.272)
    LEG_CY    = 0.218        # centre of legend card — well below separator
    LEG_CARD_H = 0.086
    section_bg(ax, 0.500, LEG_CY, 0.930, LEG_CARD_H,
               fc=SHADOW_CLR, alpha=0.22, ec=UTS_BLUE, r=0.012)

    # "LEGEND" header bar
    LEG_HDR_Y = LEG_CY + LEG_CARD_H/2 - 0.016
    box(ax, 0.500, LEG_HDR_Y, 0.910, 0.022,
        "LEGEND",
        fc=UTS_BLUE, ec=UTS_BLUE, tc="white", fs=10, bold=True, r=0.006)

    # Five evenly spaced boxes — span x=0.040…0.960, each 0.162 wide, gap 0.028
    LBOX_W  = 0.162
    LBOX_H  = 0.050
    LBOX_Y  = LEG_CY - 0.014
    LEG_XS  = [0.040 + LBOX_W/2 + i*(LBOX_W + 0.028) for i in range(5)]

    legend_items = [
        (LEG_XS[0], CL_LIGHT, CL_DARK,   CL_DARK,  "Classical logic\n(python-chess)"),
        (LEG_XS[1], QA_LIGHT, QA_DARK,   QA_DARK,  "Quantum game\naction mode"),
        (LEG_XS[2], QASM_BG,  QASM_EDGE, "white",  "QASM generation\n& backend call"),
        (LEG_XS[3], QK_LIGHT, QK_DARK,   QK_DARK,  "Quokka quantum\nbackend / result"),
        (LEG_XS[4], WIN_BG,   "#0D3B1A", "white",  "Terminal game\nstate"),
    ]
    for lx, fc, ec, tc, lbl in legend_items:
        box(ax, lx, LBOX_Y, LBOX_W, LBOX_H, lbl,
            fc=fc, ec=ec, tc=tc, fs=9, r=0.010)

    # ── Quantum mechanics reference ───────────────────────────────────────────
    QM_Y = 0.108
    QM_H  = 0.088
    section_bg(ax, 0.500, QM_Y, 0.930, QM_H,
               fc=QA_DARK, alpha=0.07, ec=QA_DARK, r=0.012)

    ax.text(0.500, QM_Y + QM_H/2 - 0.010, "QUANTUM MECHANICS USED IN THIS GAME",
            ha="center", va="center", fontsize=10,
            fontweight="bold", color=UTS_BLUE, zorder=2)

    qm_lines = [
        ("Superposition",  "H gate / Ry rotation  →  piece exists on multiple squares simultaneously"),
        ("Entanglement",   "CX gate  →  two pieces share a correlated quantum state; measuring one collapses the other"),
        ("Measurement",    "Quokka shot histogram  →  resolves branch with correct probability, no hard-coding"),
        ("Interference",   "Ry + Rz + H gates  →  merge success probability depends on move history & path balance"),
    ]
    LINE_START_Y = QM_Y + QM_H/2 - 0.028
    CONCEPT_X    = 0.055
    DETAIL_X     = 0.225
    LINE_GAP     = 0.019
    for i, (concept, detail) in enumerate(qm_lines):
        y_pos = LINE_START_Y - i * LINE_GAP
        ax.text(CONCEPT_X, y_pos, f"{concept}:",
                ha="left", va="center", fontsize=9,
                fontweight="bold", color=QA_DARK, zorder=2)
        ax.text(DETAIL_X, y_pos, detail,
                ha="left", va="center", fontsize=9,
                color=DARK_TEXT, zorder=2)

    # ── Footer ────────────────────────────────────────────────────────────────
    ax.text(0.500, 0.038,
            "Group 5  ·  Intro to Quantum Computing — UTS  ·  Assessment 4: Final Project  ·  2026",
            ha="center", va="center", fontsize=9,
            color=DIM_TEXT, style="italic")

    # ── Outer border ──────────────────────────────────────────────────────────
    outer = FancyBboxPatch(
        (0.018, 0.018), 0.964, 0.964,
        boxstyle="round,pad=0,rounding_size=0.012",
        linewidth=3, edgecolor=UTS_BLUE,
        facecolor="none", zorder=8,
    )
    ax.add_patch(outer)

    # ── Save ──────────────────────────────────────────────────────────────────
    out = os.path.join(OUTPUT_DIR, "game_flow_diagram.png")
    fig.savefig(out, dpi=DPI, bbox_inches="tight",
                pad_inches=0.18, facecolor=BG)
    plt.close(fig)
    print(f"  ✓  game_flow_diagram.png  ({os.path.getsize(out)//1024} KB)")


if __name__ == "__main__":
    print("\nQuantum Chess — Game Flow Diagram Generator  (v2)")
    main()
    print("Done.")
