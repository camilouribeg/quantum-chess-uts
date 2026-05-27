#!/usr/bin/env python3
"""
Quantum Chess -- Circuit Diagram Generator
==========================================
Generates 4 publication-quality circuit diagrams for the project plan report.

Run from the project root:
    python generate_circuit_diagrams.py

Requires:
    pip install qiskit pylatexenc matplotlib pillow
"""

import io
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image as PILImage, ImageDraw as PILDraw

from qiskit import QuantumCircuit
from qiskit.circuit import Parameter

# ---------------------------------------------------------------------------
# Colour palette  (from report/project_plan/main.tex definecolor)
# ---------------------------------------------------------------------------
UTS_BLUE    = "#003088"   # \definecolor{utsblue}{HTML}{003088}
HEADER_BLUE = "#DCE8F6"   # \definecolor{tableheader}{HTML}{DCE8F6}
ANNOT_BG    = "#edf3fc"

_h = lambda h: tuple(int(h.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
UTS_BLUE_RGB  = _h(UTS_BLUE)
ANNOT_BG_RGB  = _h(ANNOT_BG)
WHITE_RGB     = (255, 255, 255)

QISKIT_STYLE = {
    "backgroundcolor": "#ffffff",
    "linecolor":       "#1a2744",
    "textcolor":       UTS_BLUE,
    "gatefacecolor":   HEADER_BLUE,
    "gatetextcolor":   UTS_BLUE,
    "subtextcolor":    UTS_BLUE,
    "creglinecolor":   "#4a6490",
    "fontsize":        17,
    "subfontsize":     13,
    "showindex":       False,
    "compress":        True,
    "margin":          [0.6, 0.3, 0.2, 0.15],
    "displaycolor": {
        "h":       [HEADER_BLUE, UTS_BLUE],
        "ry":      [HEADER_BLUE, UTS_BLUE],
        "rz":      [HEADER_BLUE, UTS_BLUE],
        "cx":      [HEADER_BLUE, UTS_BLUE],
        "measure": ["#dce8f6", UTS_BLUE],
    },
}

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "report", "project_plan", "media",
)
os.makedirs(OUTPUT_DIR, exist_ok=True)

RENDER_DPI = 200
FINAL_DPI  = 250


# ---------------------------------------------------------------------------
# Render a text panel (title or annotation) as a PIL image using matplotlib
# so that all Unicode / math characters are supported.
# ---------------------------------------------------------------------------
def _text_panel(
    lines: list[str],
    width_px: int,
    height_px: int,
    bg: str,
    fg: str,
    fontsize: float,
    bold: bool = False,
    top_rule: bool = False,
) -> PILImage.Image:
    """Render lines of text into a PIL image of exact (width_px x height_px)."""
    w_in = width_px / RENDER_DPI
    h_in = height_px / RENDER_DPI

    fig = plt.figure(figsize=(w_in, h_in), facecolor=bg)
    ax  = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor(bg)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    if top_rule:
        ax.axhline(0.97, color=fg, linewidth=1.5, xmin=0.01, xmax=0.99)

    n = len(lines)
    fw = "bold" if bold else "normal"
    for i, line in enumerate(lines):
        y = 1.0 - (i + 1) / (n + 1)
        ax.text(
            0.5, y, line,
            ha="center", va="center",
            fontsize=fontsize, fontweight=fw,
            color=fg, transform=ax.transAxes,
        )

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=RENDER_DPI, facecolor=bg)
    buf.seek(0)
    img = PILImage.open(buf).copy()
    plt.close(fig)

    # Crop/pad to exact requested pixel size
    img = img.crop((0, 0, width_px, height_px))
    return img


# ---------------------------------------------------------------------------
# Core compositor
# ---------------------------------------------------------------------------
def _build_and_save(
    qc: QuantumCircuit,
    title: str,
    annotations: list[str],
    filename: str,
    scale: float = 2.0,
) -> None:

    # ── 1. Render qiskit circuit ──────────────────────────────────────────────
    fig = qc.draw(
        "mpl",
        style=QISKIT_STYLE,
        scale=scale,
        initial_state=False,   # omit |0⟩ labels to avoid left-edge clipping
        plot_barriers=True,
        fold=-1,
    )
    buf = io.BytesIO()
    fig.savefig(
        buf, format="png", dpi=RENDER_DPI,
        bbox_inches="tight", pad_inches=0.20,
        facecolor="white",
    )
    buf.seek(0)
    circ_img = PILImage.open(buf).copy()
    plt.close(fig)

    # Ensure a minimum width so annotations always have room
    MIN_W = int(7.2 * RENDER_DPI)   # 7.2 inches — wide enough for all annotations
    raw_w, raw_h = circ_img.size
    if raw_w < MIN_W:
        padded = PILImage.new("RGB", (MIN_W, raw_h), WHITE_RGB)
        padded.paste(circ_img, ((MIN_W - raw_w) // 2, 0))
        circ_img = padded

    cw, ch = circ_img.size

    # ── 2. Render title panel (dark blue bar) ─────────────────────────────────
    TITLE_H = int(0.50 * RENDER_DPI)
    title_img = _text_panel(
        [title], cw, TITLE_H,
        bg=UTS_BLUE, fg="white",
        fontsize=13.5, bold=True,
    )

    # ── 3. Render annotation panel (light blue strip) ─────────────────────────
    ANN_LINE_H = int(0.33 * RENDER_DPI)
    ANN_PAD    = int(0.20 * RENDER_DPI)
    ANN_H      = ANN_PAD + ANN_LINE_H * len(annotations)
    ann_img = _text_panel(
        annotations, cw, ANN_H,
        bg=ANNOT_BG, fg=UTS_BLUE,
        fontsize=8.5, top_rule=True,     # slightly smaller so long lines fit
    )

    # ── 4. Stack: title / circuit / annotation ────────────────────────────────
    total_h = TITLE_H + ch + ANN_H
    canvas  = PILImage.new("RGB", (cw, total_h), WHITE_RGB)
    canvas.paste(title_img, (0, 0))
    canvas.paste(circ_img,  (0, TITLE_H))
    canvas.paste(ann_img,   (0, TITLE_H + ch))

    # ── 5. Outer border ───────────────────────────────────────────────────────
    draw = PILDraw.Draw(canvas)
    B = 4
    draw.rectangle([B, B, cw - B - 1, total_h - B - 1],
                   outline=UTS_BLUE_RGB, width=B)

    # ── 6. Save ───────────────────────────────────────────────────────────────
    path = os.path.join(OUTPUT_DIR, filename)
    canvas.save(path, "PNG", dpi=(FINAL_DPI, FINAL_DPI))
    size_kb = os.path.getsize(path) // 1024
    print(f"  ✓  {filename}  ({size_kb} KB)")


# ---------------------------------------------------------------------------
# Diagram 1 -- Superposition  (split move)
# ---------------------------------------------------------------------------
def diagram_superposition() -> None:
    qc = QuantumCircuit(1, 1)
    qc.h(0)
    qc.barrier()
    qc.measure(0, 0)

    _build_and_save(
        qc,
        title="Circuit 1 — Create Superposition  (Split Move)",
        annotations=[
            r"|$\psi\rangle$  =  H|0$\rangle$  =  (1/$\sqrt{2}$)(|0$\rangle$ + |1$\rangle$)"
            r"     $\rightarrow$     P(Branch A) = P(Branch B) = 50%",
            "Game context: a split move applies H, placing the piece in superposition across two legal target squares.",
            r"Measuring |$\psi\rangle$ collapses the piece to exactly one square with equal 50% probability.",
        ],
        filename="image13_superposition_clean.png",
    )


# ---------------------------------------------------------------------------
# Diagram 2 -- Probability Accumulation  (quantum energy / bias)
# ---------------------------------------------------------------------------
def diagram_probability_accumulation() -> None:
    theta_n = Parameter("θₙ")
    qc = QuantumCircuit(1, 1)
    qc.ry(theta_n, 0)
    qc.barrier()
    qc.measure(0, 0)

    _build_and_save(
        qc,
        title="Circuit 2 — Probability Accumulation  (Quantum Energy Bias)",
        annotations=[
            r"$\theta_n = 2\arcsin\!\left(\sqrt{\dfrac{1}{1+n^{-2}}}\right)$"
            r"     where  $n$ = number of moves made on the favoured branch",
            r"$n=1 \Rightarrow P(|1\rangle)=50\%$     "
            r"$n=2 \Rightarrow 80\%$     "
            r"$n=3 \Rightarrow 90\%$     "
            r"$n=4 \Rightarrow 94\%$     "
            r"$n=5 \Rightarrow 96\%$",
            r"Game context: spending Quantum Energy shifts $\theta_n$, biasing the $R_y$ rotation toward one branch.",
        ],
        filename="image17_probability_clean.png",
    )


# ---------------------------------------------------------------------------
# Diagram 3 -- Bell State  (entanglement)
# ---------------------------------------------------------------------------
def diagram_bell_state() -> None:
    qc = QuantumCircuit(2, 2)
    qc.h(0)
    qc.cx(0, 1)
    qc.barrier()
    qc.measure([0, 1], [0, 1])

    _build_and_save(
        qc,
        title="Circuit 3 — Bell State  (Entanglement)",
        annotations=[
            r"$|\Phi^+\rangle = \frac{1}{\sqrt{2}}(|00\rangle + |11\rangle)$"
            r"   — used when pieces share the same branch index  (phi Bell state)",
            r"$|\Psi^-\rangle = \frac{1}{\sqrt{2}}(|01\rangle + |10\rangle)$"
            r"   — used when pieces land on opposite branch indices  (psi Bell state)",
            "Game context: two pieces occupying the same superposed square become entangled.",
            "Measuring one piece instantly determines the position of the other.",
        ],
        filename="image13_clean.png",
    )


# ---------------------------------------------------------------------------
# Diagram 4 -- Interference-Based Merge  (merge move)
# ---------------------------------------------------------------------------
def diagram_interference_merge() -> None:
    theta     = Parameter("θ")
    delta_phi = Parameter("Δφ")

    qc = QuantumCircuit(1, 1)
    qc.ry(theta, 0)
    qc.rz(delta_phi, 0)
    qc.h(0)
    qc.barrier()
    qc.measure(0, 0)

    _build_and_save(
        qc,
        title="Circuit 4 — Interference-Based Merge  (Merge Move)",
        annotations=[
            r"$P(\mathrm{merge}) = \frac{1 + \sin\theta \cdot \cos\Delta\phi}{2}$"
            r"          $P(\mathrm{fail}) = \frac{1 - \sin\theta \cdot \cos\Delta\phi}{2}$",
            r"$\Delta\phi = \frac{\pi}{2}"
            r"\left(1 - e^{-\kappa\left[w_N\left(1-\frac{\min N}{\max N}\right)"
            r"+w_D\left(1-\frac{\min D}{\max D}\right)\right]}\right)$",
            r"$\theta$ encodes branch weighting  $\cdot$  "
            r"$\Delta\phi$ encodes path-history difference (moves $N$, distance $D$)",
            r"Identical histories $\Rightarrow \Delta\phi \approx 0$ (constructive)"
            r"  $\cdot$  Very different $\Rightarrow \Delta\phi \approx \pi/2$ (destructive)",
        ],
        filename="image10_interference_clean.png",
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("\nQuantum Chess — Circuit Diagram Generator")
    print(f"Output  →  {OUTPUT_DIR}\n")

    diagram_superposition()
    diagram_probability_accumulation()
    diagram_bell_state()
    diagram_interference_merge()

    print("\nDone. Recompile the LaTeX report to see the updated figures.")
