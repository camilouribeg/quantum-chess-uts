# Quantum Chess

A chess variant where pieces can be in superposition, become entangled, and collapse probabilistically. Built for the UTS Introduction to Quantum Computing course (2026).

Every quantum outcome — split probabilities, collapse results, merge success — comes from a real circuit executed live on the [Quokka](https://quokkacomputing.com) quantum simulator. Nothing is pre-computed or faked.

**Live demo:** https://huggingface.co/spaces/camilouribeg/quantum-chess

---

## Quantum moves

On your turn you can play a standard chess move, or use one of these:

**Split** — the piece enters superposition across two squares. A parameterised `U(θ)` circuit runs on Quokka; the shot histogram becomes the branch probability distribution. The angle θ is derived from piece type, board geometry, entanglement count, and clock pressure — so the circuit structure changes every time.

**Collapse / Measure** — forces a superposed piece to resolve to one square. Quokka runs a single-qubit collapse circuit (or multi-qubit if the piece is entangled) and the result picks the branch.

**Merge** — attempts to reunite a split piece onto one square. Success probability depends on how balanced the two branches are and how similar their move histories are (quantum interference). An `Ry + Rz + H` circuit encodes this. If the merge fails, the piece collapses instead.

**Entangle** — links two pieces with a Bell-state circuit (`H + CX`). After entanglement, collapsing one piece immediately determines the other.

**Panic** — collapses all your superposed pieces at once. Useful when you're about to lose a quantum piece you can't afford to have in the wrong place.

Classical move legality, check, checkmate, and stalemate are handled by `python-chess` on the classical projection of the board (each quantum piece sits on its anchor square for the purposes of legality checks).

---

## Quantum circuits

Each action builds an OpenQASM 2.0 circuit at runtime based on the current game state. The circuit is sent to `POST /qsim/qasm` on Quokka and the shot counts drive the outcome.

| Move | Circuit | Dynamic inputs |
|------|---------|---------------|
| Split | `U(θ,0,0)`, phase gate, H layers, CX for ancillas | piece type, distances, legal count, entanglement, clock |
| Collapse | `U(θ,0,0)`, CX for entangled partners | current branch probability |
| Merge | `Ry(θ) + Rz(Δφ) + H` interference | branch balance, move count, path distance |
| Entangle | `H + CX` (Bell state) | first piece probability |

---

## Running it

**Hosted (no install):**
Open https://huggingface.co/spaces/camilouribeg/quantum-chess in any browser.

**Google Colab:**
Open `Untitled0.ipynb`, run all cells. The last cell launches Gradio and prints a public share link valid for 7 days.

**Local:**
```bash
pip install -r requirements.txt
python app.py
```
The Quokka URL defaults to `https://quokka1.quokkacomputing.com`. You can change it in the UI under *Quantum backend settings*.

---

## Files

```
app.py                               Gradio app — deployed to HF Spaces
Untitled0.ipynb                      Colab notebook version (same code)
G5_quantum_chess_prototype (3).ipynb Earlier prototype (text-based UI)
requirements.txt
generate_circuit_diagrams.py         Generates circuit PNGs for the report
generate_game_flow_diagram.py        Generates the game flow diagram
report/                              Project plan LaTeX source + figures
```

---

## Group 5

UTS Introduction to Quantum Computing — 2026

| Name | Student ID | Role |
|------|-----------|------|
| Camilo Uribe | 25416518 | Frontend, Documentation, Web Hosting |
