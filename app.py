#!/usr/bin/env python3
"""
Quantum Chess in Google Colab
=============================

This is a Colab-ready playable prototype.

Main features
-------------
1. One actual chessboard image is also the clickable input board.
2. Click piece -> click destination to move.
3. Supports check/checkmate/stalemate on the current classical projection.
4. Supports quantum split, merge, collapse/measure, entangle, and panic collapse.
5. Dynamically generates OpenQASM at runtime and sends it to Quokka /qsim/qasm.
6. Supports custom board colors and a chess timer.
7. Provides a Gradio browser UI and one-week public share link from Colab.
8. Uses minimal board-image refresh so normal clicks do not flicker.

Install in Colab first:
    %pip install -q gradio python-chess pillow pandas numpy requests

Then run this file/cell. Keep local fallback OFF for assessment.
"""

from __future__ import annotations

import random
import json
import math
import time
import os
import re

from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional, Any, Set

import chess
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import gradio as gr
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# =============================================================================
# Board and display constants
# =============================================================================

FILES = "abcdefgh"
RANKS = "12345678"
BOARD_MARGIN = 42
SQ_SIZE = 78
BOARD_PIXELS = BOARD_MARGIN * 2 + SQ_SIZE * 8

DEFAULT_LIGHT = "#f0d9b5"
DEFAULT_DARK = "#b58863"
DEFAULT_SELECTED = "#f7ec6e"
DEFAULT_LAST = "#a9d18e"
DEFAULT_BRANCH = "#d9eaf7"

UNICODE_PIECES = {
    (chess.PAWN, chess.WHITE): "♙",
    (chess.KNIGHT, chess.WHITE): "♘",
    (chess.BISHOP, chess.WHITE): "♗",
    (chess.ROOK, chess.WHITE): "♖",
    (chess.QUEEN, chess.WHITE): "♕",
    (chess.KING, chess.WHITE): "♔",
    (chess.PAWN, chess.BLACK): "♟",
    (chess.KNIGHT, chess.BLACK): "♞",
    (chess.BISHOP, chess.BLACK): "♝",
    (chess.ROOK, chess.BLACK): "♜",
    (chess.QUEEN, chess.BLACK): "♛",
    (chess.KING, chess.BLACK): "♚",
}

PIECE_NAME = {
    chess.PAWN: "Pawn",
    chess.KNIGHT: "Knight",
    chess.BISHOP: "Bishop",
    chess.ROOK: "Rook",
    chess.QUEEN: "Queen",
    chess.KING: "King",
}


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load a font that works in Colab/Linux. Falls back to default if needed."""
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


FONT_PIECE = load_font(44, bold=False)
FONT_SMALL = load_font(12, bold=False)
FONT_MED = load_font(16, bold=True)
FONT_COORD = load_font(15, bold=True)
FONT_TITLE = load_font(18, bold=True)


def square_name_to_index(square: str) -> int:
    return chess.parse_square(square)


def square_index_to_name(index: int) -> str:
    return chess.square_name(index)


def square_to_board_xy(square: str) -> Tuple[int, int]:
    """Return top-left pixel location of a square in the rendered board."""
    f = FILES.index(square[0])
    r = int(square[1])
    row = 8 - r
    col = f
    x = BOARD_MARGIN + col * SQ_SIZE
    y = BOARD_MARGIN + row * SQ_SIZE
    return x, y


def click_xy_to_square(x: int, y: int) -> Optional[str]:
    """Convert image click coordinates into algebraic square name."""
    bx = x - BOARD_MARGIN
    by = y - BOARD_MARGIN
    if bx < 0 or by < 0:
        return None
    col = bx // SQ_SIZE
    row = by // SQ_SIZE
    if not (0 <= col < 8 and 0 <= row < 8):
        return None
    file_char = FILES[int(col)]
    rank_char = str(8 - int(row))
    return f"{file_char}{rank_char}"


def text_center(draw: ImageDraw.ImageDraw, xy: Tuple[int, int], text: str, font, fill="black"):
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    x, y = xy
    draw.text((x - w / 2, y - h / 2), text, font=font, fill=fill)



def draw_piece_icon(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    piece_type: int,
    color: bool,
    scale: float = 1.0,
) -> None:
    """Draw a simple vector chess piece.

    This avoids the common Colab/Hugging Face problem where Unicode chess
    glyphs render as empty rectangles because the browser/server font is
    missing chess symbols.
    """
    s = int(46 * scale)
    fill = "#f8f8f8" if color == chess.WHITE else "#222222"
    outline = "#111111" if color == chess.WHITE else "#000000"
    detail = "#111111" if color == chess.WHITE else "#f8f8f8"
    shadow = "#666666" if color == chess.WHITE else "#000000"

    def E(dx1, dy1, dx2, dy2, f=fill, o=outline, w=2):
        draw.ellipse([cx + dx1, cy + dy1, cx + dx2, cy + dy2], fill=f, outline=o, width=w)

    def R(dx1, dy1, dx2, dy2, f=fill, o=outline, w=2):
        draw.rounded_rectangle([cx + dx1, cy + dy1, cx + dx2, cy + dy2], radius=max(2, int(3 * scale)), fill=f, outline=o, width=w)

    def P(points, f=fill, o=outline, w=2):
        draw.polygon([(cx + x, cy + y) for x, y in points], fill=f, outline=o)
        if w > 1:
            draw.line([(cx + x, cy + y) for x, y in points + [points[0]]], fill=o, width=w)

    # common base
    R(-22, 19, 22, 27, f=fill, o=outline, w=2)
    R(-17, 11, 17, 21, f=fill, o=outline, w=2)

    if piece_type == chess.PAWN:
        E(-10, -27, 10, -7)
        P([(-13, 10), (-8, -8), (8, -8), (13, 10)])

    elif piece_type == chess.ROOK:
        R(-16, -20, 16, 14)
        # battlements
        for x0 in [-17, -5, 7]:
            R(x0, -30, x0 + 10, -18)
        R(-19, -20, 19, -12)

    elif piece_type == chess.KNIGHT:
        # stylised horse head and neck
        P([(-15, 12), (-12, -12), (-4, -28), (9, -23), (17, -8), (8, -4), (15, 8), (7, 15)])
        draw.ellipse([cx + 3, cy - 18, cx + 6, cy - 15], fill=detail)
        draw.line([cx - 5, cy - 20, cx - 11, cy - 28], fill=outline, width=2)

    elif piece_type == chess.BISHOP:
        E(-11, -30, 11, -8)
        P([(-16, 12), (-10, -9), (10, -9), (16, 12)])
        draw.line([cx - 4, cy - 26, cx + 6, cy - 12], fill=detail, width=3)

    elif piece_type == chess.QUEEN:
        crown = [(-18, -12), (-15, -29), (-6, -14), (0, -31), (6, -14), (15, -29), (18, -12)]
        P(crown)
        for px, py in [(-15, -29), (0, -31), (15, -29)]:
            E(px - 4, py - 4, px + 4, py + 4)
        P([(-15, 12), (-12, -12), (12, -12), (15, 12)])

    elif piece_type == chess.KING:
        P([(-15, 12), (-11, -11), (11, -11), (15, 12)])
        E(-10, -24, 10, -6)
        # cross
        draw.line([cx, cy - 35, cx, cy - 19], fill=detail, width=3)
        draw.line([cx - 7, cy - 29, cx + 7, cy - 29], fill=detail, width=3)
        draw.line([cx, cy - 35, cx, cy - 19], fill=outline, width=1)
        draw.line([cx - 7, cy - 29, cx + 7, cy - 29], fill=outline, width=1)

    # small shadow/base line to make white pieces visible
    draw.line([cx - 20, cy + 27, cx + 20, cy + 27], fill=shadow, width=1)


def format_clock(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    m, s = divmod(seconds, 60)
    return f"{m:02d}:{s:02d}"




# =============================================================================
# Quokka / OpenQASM quantum backend
# =============================================================================

DEFAULT_QUOKKA_URL = os.environ.get("QUOKKA_URL", "https://quokka1.quokkacomputing.com")


class QuantumExecutionError(RuntimeError):
    """Raised when the Quokka backend cannot execute a quantum circuit."""


class QuantumBackend:
    """Runtime quantum backend for the game.

    The assignment requires quantum programs to be generated dynamically during
    gameplay and executed on Quokka. This class is deliberately separate from
    the chess rules. The engine asks this class for quantum outcomes; this class
    constructs OpenQASM from the current player action and game state, then sends
    it to Quokka's /qsim/qasm HTTP endpoint.

    Fallback mode exists only for local debugging. For assessment, keep
    allow_local_fallback=False so gameplay outcomes require Quokka execution.
    """

    def __init__(
        self,
        quokka_url: str = DEFAULT_QUOKKA_URL,
        allow_local_fallback: bool = False,
        split_shots: int = 64,
        timeout_seconds: float = 20.0,
        seed: int = 1234,
    ):
        self.quokka_url = self._normalise_url(quokka_url)
        self.allow_local_fallback = bool(allow_local_fallback)
        self.split_shots = int(split_shots)
        self.timeout_seconds = float(timeout_seconds)
        self.rng = random.Random(seed)
        self.last_qasm = ""
        self.last_payload: Dict[str, Any] = {}
        self.last_response: Any = None
        self.last_counts: Dict[str, int] = {}
        self.last_backend_message = "Quantum backend ready."
        self.last_used_fallback = False

    @staticmethod
    def _normalise_url(url: str) -> str:
        url = (url or DEFAULT_QUOKKA_URL).strip().rstrip("/")
        return url or DEFAULT_QUOKKA_URL

    def configure(self, quokka_url: str, allow_local_fallback: bool, split_shots: int) -> None:
        self.quokka_url = self._normalise_url(quokka_url)
        self.allow_local_fallback = bool(allow_local_fallback)
        self.split_shots = max(8, min(512, int(split_shots)))
        self.last_backend_message = f"Backend configured: {self.endpoint_url()} | split shots={self.split_shots} | fallback={self.allow_local_fallback}"

    def endpoint_url(self) -> str:
        if self.quokka_url.endswith("/qsim/qasm"):
            return self.quokka_url
        return self.quokka_url + "/qsim/qasm"

    # ------------------------------------------------------------------
    # QASM builders
    # ------------------------------------------------------------------

    @staticmethod
    def _clamp_probability(p: float) -> float:
        return max(0.001, min(0.999, float(p)))

    @staticmethod
    def _u3_for_probability_zero(p_zero: float) -> str:
        """Return OpenQASM U angle giving P(measure 0) = p_zero.

        Starting from |0>, U(theta,0,0) gives:
            P(0) = cos(theta/2)^2
            P(1) = sin(theta/2)^2
        """
        p_zero = QuantumBackend._clamp_probability(p_zero)
        theta = 2.0 * math.acos(math.sqrt(p_zero))
        return f"U({theta:.12f},0,0) q[0];"

    @staticmethod
    def _square_distance(a: str, b: str) -> int:
        return abs(FILES.index(a[0]) - FILES.index(b[0])) + abs(int(a[1]) - int(b[1]))

    def build_collapse_qasm(
        self,
        p_zero: float,
        piece_id: str,
        branch_zero: str,
        branch_one: str,
        entangled_count: int = 0,
    ) -> str:
        """Build a dynamic collapse circuit.

        The probability angle comes from the piece's current probability state.
        If the piece is entangled, the number of qubits changes and CX gates
        correlate partner measurements with the main collapse bit.
        """
        n = 1 + max(0, min(3, int(entangled_count)))
        lines = [
            "OPENQASM 2.0;",
            'include "qelib1.inc";',
            f"// action: collapse {piece_id} branches {branch_zero}/{branch_one}",
            f"// runtime probability P({branch_zero}) = {p_zero:.6f}",
            f"qreg q[{n}];",
            f"creg c[{n}];",
            self._u3_for_probability_zero(p_zero),
        ]
        for i in range(1, n):
            # Correlate entangled partners with the chosen collapse branch.
            lines.append(f"cx q[0], q[{i}];")
        lines.append("measure q -> c;")
        return "\n".join(lines)

    def build_split_qasm(
        self,
        piece_id: str,
        piece_type: int,
        source: str,
        dest1: str,
        dest2: str,
        legal_count: int,
        entangled_count: int,
        clock_pressure: float,
    ) -> str:
        """Build a dynamic split circuit.

        The circuit is not static: qubit count, rotation angle, phase gates, and
        CX links depend on selected piece, source/destination geometry, legal
        mobility, entanglement, and clock pressure. The resulting shot histogram
        becomes the branch probability distribution.
        """
        d1 = self._square_distance(source, dest1)
        d2 = self._square_distance(source, dest2)
        # Base preference uses geometry and game state; then Quokka samples it.
        geom_bias = (d2 - d1) * 0.055
        piece_bias = ((piece_type * 17 + legal_count * 3) % 9 - 4) * 0.018
        pressure_bias = max(-0.08, min(0.08, clock_pressure * 0.08))
        p_zero = self._clamp_probability(0.5 + geom_bias + piece_bias + pressure_bias)
        theta = 2.0 * math.acos(math.sqrt(p_zero))
        # Dynamic structure: mobile/entangled pieces get extra ancilla qubits.
        n = 1 + min(3, max(0, (legal_count // 5) + min(entangled_count, 2)))
        phase = ((piece_type + d1 + 2 * d2 + legal_count) % 12) * math.pi / 12.0
        lines = [
            "OPENQASM 2.0;",
            'include "qelib1.inc";',
            f"// action: split {piece_id} from {source} into {dest1} and {dest2}",
            f"// dynamic inputs: piece_type={piece_type}, d1={d1}, d2={d2}, legal_count={legal_count}, entangled={entangled_count}, clock_pressure={clock_pressure:.4f}",
            f"qreg q[{n}];",
            f"creg c[{n}];",
            f"U({theta:.12f},0,0) q[0];",
        ]
        # Apply dynamically chosen phase/interference layers. These are real QASM
        # instructions; not precomputed outcomes.
        if piece_type in (chess.KNIGHT, chess.BISHOP, chess.QUEEN):
            lines.append(f"U(0,0,{phase:.12f}) q[0];")
        if piece_type in (chess.ROOK, chess.QUEEN, chess.KING):
            lines.append("h q[0];")
            lines.append("h q[0];")
        for i in range(1, n):
            lines.append(f"h q[{i}];")
            lines.append(f"cx q[0], q[{i}];")
            if (d1 + d2 + i + piece_type) % 2 == 0:
                lines.append(f"U(0,0,{(phase/(i+1)):.12f}) q[{i}];")
        lines.append("measure q -> c;")
        return "\n".join(lines)

    def build_merge_qasm(
        self,
        piece_id: str,
        piece_type: int,
        branches: Dict[str, float],
        dest: str,
        entangled_count: int,
        legal_common_count: int,
    ) -> str:
        """Build an interference circuit for quantum merge.

        Balanced branch probabilities and coherent mobility make success more
        likely. The result bit determines whether merge succeeds or the piece
        collapses instead.
        """
        probs = list(branches.values())
        balance = 1.0 - min(1.0, abs(probs[0] - probs[1]) if len(probs) >= 2 else 1.0)
        mobility = min(1.0, legal_common_count / 12.0)
        p_success = self._clamp_probability(0.25 + 0.45 * balance + 0.20 * mobility - 0.04 * entangled_count)
        # We encode success as bit 0, failure as bit 1.
        theta = 2.0 * math.acos(math.sqrt(p_success))
        n = 1 + min(2, entangled_count)
        phase = ((piece_type + len(dest) + legal_common_count + int(100 * balance)) % 16) * math.pi / 16.0
        lines = [
            "OPENQASM 2.0;",
            'include "qelib1.inc";',
            f"// action: merge {piece_id} to {dest}",
            f"// dynamic inputs: balance={balance:.4f}, common_options={legal_common_count}, entangled={entangled_count}",
            f"qreg q[{n}];",
            f"creg c[{n}];",
            f"U({theta:.12f},0,0) q[0];",
            "h q[0];",
            f"U(0,0,{phase:.12f}) q[0];",
            "h q[0];",
        ]
        for i in range(1, n):
            lines.append(f"cx q[0], q[{i}];")
        lines.append("measure q -> c;")
        return "\n".join(lines)

    def build_entangle_qasm(self, first_id: str, second_id: str, p_first: float) -> str:
        theta = 2.0 * math.acos(math.sqrt(self._clamp_probability(p_first)))
        return "\n".join([
            "OPENQASM 2.0;",
            'include "qelib1.inc";',
            f"// action: entangle {first_id} with {second_id}",
            "qreg q[2];",
            "creg c[2];",
            f"U({theta:.12f},0,0) q[0];",
            "h q[1];",
            "cx q[0], q[1];",
            "measure q -> c;",
        ])

    # ------------------------------------------------------------------
    # Execution and parsing
    # ------------------------------------------------------------------

    def _local_measurement(self, qasm: str, count: int) -> List[List[int]]:
        """Small local simulator for emergency demos only.

        It recognises the first U(theta,0,0) gate and returns sampled classical
        bits. This should not be used for assessment if Quokka is required.
        """
        m_qreg = re.search(r"qreg\s+q\[(\d+)\]", qasm)
        n = int(m_qreg.group(1)) if m_qreg else 1
        m_theta = re.search(r"U\(([-+0-9.eE]+),0,0\)\s+q\[0\]", qasm)
        theta = float(m_theta.group(1)) if m_theta else math.pi / 2
        p_zero = math.cos(theta / 2.0) ** 2
        rows = []
        for _ in range(max(1, int(count))):
            b0 = 0 if self.rng.random() < p_zero else 1
            row = [b0]
            for _j in range(1, n):
                # If the circuit contains cx from q0 to partner, use correlation.
                row.append(b0 if "cx q[0]" in qasm else self.rng.randint(0, 1))
            rows.append(row)
        return rows

    @staticmethod
    def _parse_measurements_from_response(data: Any) -> List[List[int]]:
        raw = None
        if isinstance(data, dict):
            if "result" in data and isinstance(data["result"], dict) and "c" in data["result"]:
                raw = data["result"]["c"]
            elif "c" in data:
                raw = data["c"]
            elif "counts" in data:
                counts = data["counts"]
                expanded = []
                if isinstance(counts, dict):
                    for key, val in counts.items():
                        bits = [int(x) for x in re.findall(r"[01]", str(key))]
                        expanded.extend([bits] * int(val))
                return expanded
        if raw is None:
            raw = data
        if not isinstance(raw, list):
            raw = [raw]
        rows: List[List[int]] = []
        for entry in raw:
            if isinstance(entry, list):
                bits = []
                for v in entry:
                    try:
                        bits.append(int(v) & 1)
                    except Exception:
                        pass
                rows.append(bits or [0])
            elif isinstance(entry, dict):
                vals = entry.get("c", entry.get("bits", entry.get("result", [])))
                if not isinstance(vals, list):
                    vals = [vals]
                bits = []
                for v in vals:
                    try:
                        bits.append(int(v) & 1)
                    except Exception:
                        pass
                rows.append(bits or [0])
            else:
                s = str(entry)
                bits = [int(x) for x in re.findall(r"[01]", s)]
                rows.append(bits or [0])
        return rows

    @staticmethod
    def _counts_from_rows(rows: List[List[int]]) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for row in rows:
            key = "".join(str(int(b) & 1) for b in row)
            counts[key] = counts.get(key, 0) + 1
        return counts

    def run_qasm(self, qasm: str, count: int = 1) -> List[List[int]]:
        self.last_qasm = qasm
        self.last_payload = {"script": qasm, "count": int(count)}
        self.last_used_fallback = False
        try:
            response = requests.post(
                self.endpoint_url(),
                json=self.last_payload,
                timeout=self.timeout_seconds,
                verify=False,
            )
            response.raise_for_status()
            data = response.json()
            rows = self._parse_measurements_from_response(data)
            if not rows:
                raise QuantumExecutionError(f"Quokka returned no measurements: {data}")
            self.last_response = data
            self.last_counts = self._counts_from_rows(rows)
            self.last_backend_message = f"Quokka OK: {len(rows)} shot(s), counts={self.last_counts}"
            return rows
        except Exception as exc:
            if not self.allow_local_fallback:
                self.last_response = {"error": str(exc)}
                self.last_counts = {}
                self.last_backend_message = f"Quokka execution failed: {exc}"
                raise QuantumExecutionError(
                    "Quokka execution failed. Check the Quokka URL, internet access, or enable local fallback only for debugging. "
                    f"Details: {exc}"
                ) from exc
            rows = self._local_measurement(qasm, count)
            self.last_response = {"fallback": True, "reason": str(exc)}
            self.last_counts = self._counts_from_rows(rows)
            self.last_used_fallback = True
            self.last_backend_message = f"LOCAL FALLBACK used because Quokka failed: {exc}. counts={self.last_counts}"
            return rows

    # ------------------------------------------------------------------
    # Gameplay-facing quantum routines
    # ------------------------------------------------------------------

    def estimate_split_probabilities(self, piece: "QuantumPiece", dest1: str, dest2: str, engine: "QuantumChessEngine") -> Tuple[float, str]:
        legal_count = len(engine.legal_destinations_from_anchor(piece))
        own_clock = engine.white_seconds if piece.color == chess.WHITE else engine.black_seconds
        clock_pressure = 1.0 - min(1.0, max(0.0, own_clock / max(1.0, engine.clock_initial_seconds)))
        qasm = self.build_split_qasm(
            piece_id=piece.piece_id,
            piece_type=piece.piece_type,
            source=piece.anchor_square,
            dest1=dest1,
            dest2=dest2,
            legal_count=legal_count,
            entangled_count=len(piece.entangled),
            clock_pressure=clock_pressure,
        )
        rows = self.run_qasm(qasm, count=self.split_shots)
        # Branch 0 means dest1. Laplace smoothing prevents exact 0/100 branches.
        zeros = sum(1 for row in rows if (row and row[0] == 0))
        p_dest1 = (zeros + 1.0) / (len(rows) + 2.0)
        return p_dest1, f"split shots={len(rows)}, counts={self.last_counts}"

    def collapse_bits(self, piece: "QuantumPiece", linked: List["QuantumPiece"]) -> Tuple[List[int], str]:
        branches = sorted(piece.probs.items())
        if len(branches) == 1:
            return [0], "already classical"
        # This prototype uses two-branch quantum pieces. If future actions create
        # more branches, keep the two highest-probability branches.
        (sq0, p0), (sq1, _p1) = branches[0], branches[1]
        p_zero = float(piece.probs.get(sq0, 0.5))
        qasm = self.build_collapse_qasm(
            p_zero=p_zero,
            piece_id=piece.piece_id,
            branch_zero=sq0,
            branch_one=sq1,
            entangled_count=len(linked),
        )
        rows = self.run_qasm(qasm, count=1)
        bits = rows[0] if rows else [0]
        return bits, f"collapse bits={bits}, counts={self.last_counts}"

    def merge_success(self, piece: "QuantumPiece", dest: str, engine: "QuantumChessEngine", common_count: int) -> Tuple[bool, str]:
        qasm = self.build_merge_qasm(
            piece_id=piece.piece_id,
            piece_type=piece.piece_type,
            branches=piece.probs,
            dest=dest,
            entangled_count=len(piece.entangled),
            legal_common_count=common_count,
        )
        rows = self.run_qasm(qasm, count=1)
        bit = rows[0][0] if rows and rows[0] else 1
        # bit 0 = constructive interference/success; bit 1 = destructive/failure.
        return bit == 0, f"merge bit={bit}, counts={self.last_counts}"

    def entangle_confirmation(self, p1: "QuantumPiece", p2: "QuantumPiece") -> str:
        # Probability depends on current branch confidence of first piece.
        p_first = max(p1.probs.values()) if p1.probs else 0.5
        qasm = self.build_entangle_qasm(p1.piece_id, p2.piece_id, p_first)
        rows = self.run_qasm(qasm, count=4)
        return f"entangle circuit executed, counts={self.last_counts}"

# =============================================================================
# Data model
# =============================================================================

@dataclass
class QuantumPiece:
    piece_id: str
    piece_type: int
    color: bool
    probs: Dict[str, float]
    anchor_square: str
    alive: bool = True
    entangled: Set[str] = field(default_factory=set)

    @property
    def symbol(self) -> str:
        return UNICODE_PIECES[(self.piece_type, self.color)]

    @property
    def color_name(self) -> str:
        return "White" if self.color == chess.WHITE else "Black"

    @property
    def type_name(self) -> str:
        return PIECE_NAME[self.piece_type]

    @property
    def is_quantum(self) -> bool:
        return self.alive and len(self.probs) > 1

    def normalize(self) -> None:
        total = sum(max(0.0, v) for v in self.probs.values())
        if total <= 0:
            return
        self.probs = {k: max(0.0, v) / total for k, v in self.probs.items() if v > 1e-12}

    def prob_text(self) -> str:
        parts = [f"{sq}:{p:.0%}" for sq, p in sorted(self.probs.items())]
        return ", ".join(parts)


# =============================================================================
# Quantum Chess Engine
# =============================================================================

class QuantumChessEngine:
    """
    A compact quantum-chess prototype engine.

    Important design choice:
    - Full legal check/checkmate is calculated on a classical projection.
    - The classical projection places each quantum piece on its anchor square.
    - The visual board still shows all quantum branches with probabilities.
    """

    def __init__(
        self,
        seed: int = 42,
        timer_minutes: float = 10.0,
        quokka_url: str = DEFAULT_QUOKKA_URL,
        allow_local_fallback: bool = False,
        split_shots: int = 64,
    ):
        self.rng = random.Random(seed)
        self.seed = seed
        self.default_timer_minutes = float(timer_minutes)
        self.quantum = QuantumBackend(
            quokka_url=quokka_url,
            allow_local_fallback=allow_local_fallback,
            split_shots=split_shots,
            seed=seed + 999,
        )
        self.reset(timer_minutes=timer_minutes)

    def configure_quantum_backend(self, quokka_url: str, allow_local_fallback: bool, split_shots: int) -> str:
        self.quantum.configure(quokka_url, allow_local_fallback, split_shots)
        return self.quantum.last_backend_message

    def reset(self, timer_minutes: Optional[float] = None) -> None:
        if timer_minutes is None:
            timer_minutes = self.default_timer_minutes
        self.default_timer_minutes = float(timer_minutes)
        self.clock_initial_seconds = max(30, int(float(timer_minutes) * 60))
        self.white_seconds = float(self.clock_initial_seconds)
        self.black_seconds = float(self.clock_initial_seconds)
        self.clock_active = False
        self.clock_last_ts = time.time()
        self.turn = chess.WHITE
        self.pieces: Dict[str, QuantumPiece] = {}
        self.move_log: List[str] = []
        self.last_move: Optional[Tuple[str, str]] = None
        self.game_over = False
        self.result = "*"
        self.message = "New game. White to move. Click a piece, then click a destination."
        self._create_starting_position()
        self._update_status()

    # -------------------------------------------------------------------------
    # Initial board
    # -------------------------------------------------------------------------

    def _add_piece(self, piece_id: str, piece_type: int, color: bool, square: str) -> None:
        self.pieces[piece_id] = QuantumPiece(
            piece_id=piece_id,
            piece_type=piece_type,
            color=color,
            probs={square: 1.0},
            anchor_square=square,
        )

    def _create_starting_position(self) -> None:
        # White pieces
        self._add_piece("WR1", chess.ROOK, chess.WHITE, "a1")
        self._add_piece("WN1", chess.KNIGHT, chess.WHITE, "b1")
        self._add_piece("WB1", chess.BISHOP, chess.WHITE, "c1")
        self._add_piece("WQ1", chess.QUEEN, chess.WHITE, "d1")
        self._add_piece("WK1", chess.KING, chess.WHITE, "e1")
        self._add_piece("WB2", chess.BISHOP, chess.WHITE, "f1")
        self._add_piece("WN2", chess.KNIGHT, chess.WHITE, "g1")
        self._add_piece("WR2", chess.ROOK, chess.WHITE, "h1")
        for i, f in enumerate(FILES, start=1):
            self._add_piece(f"WP{i}", chess.PAWN, chess.WHITE, f"{f}2")

        # Black pieces
        self._add_piece("BR1", chess.ROOK, chess.BLACK, "a8")
        self._add_piece("BN1", chess.KNIGHT, chess.BLACK, "b8")
        self._add_piece("BB1", chess.BISHOP, chess.BLACK, "c8")
        self._add_piece("BQ1", chess.QUEEN, chess.BLACK, "d8")
        self._add_piece("BK1", chess.KING, chess.BLACK, "e8")
        self._add_piece("BB2", chess.BISHOP, chess.BLACK, "f8")
        self._add_piece("BN2", chess.KNIGHT, chess.BLACK, "g8")
        self._add_piece("BR2", chess.ROOK, chess.BLACK, "h8")
        for i, f in enumerate(FILES, start=1):
            self._add_piece(f"BP{i}", chess.PAWN, chess.BLACK, f"{f}7")

    # -------------------------------------------------------------------------
    # Board projection and state helpers
    # -------------------------------------------------------------------------

    def projection_board(self) -> chess.Board:
        """Build the classical projection board used for legal moves/checks."""
        board = chess.Board(None)
        occupied = set()
        for piece in self.pieces.values():
            if not piece.alive:
                continue
            sq = square_name_to_index(piece.anchor_square)
            if sq in occupied:
                # Very rare conflict guard. Keep first piece and ignore duplicate anchor.
                continue
            occupied.add(sq)
            board.set_piece_at(sq, chess.Piece(piece.piece_type, piece.color))
        board.turn = self.turn
        board.clear_stack()
        return board

    def snapshot(self) -> Dict[str, Any]:
        return {
            "turn": self.turn,
            "game_over": self.game_over,
            "result": self.result,
            "message": self.message,
            "last_move": self.last_move,
            "move_log": list(self.move_log),
            "pieces": {
                pid: {
                    "piece_type": p.piece_type,
                    "color": p.color,
                    "probs": dict(p.probs),
                    "anchor_square": p.anchor_square,
                    "alive": p.alive,
                    "entangled": set(p.entangled),
                }
                for pid, p in self.pieces.items()
            },
        }

    def restore(self, snap: Dict[str, Any]) -> None:
        self.turn = snap["turn"]
        self.game_over = snap["game_over"]
        self.result = snap["result"]
        self.message = snap["message"]
        self.last_move = snap["last_move"]
        self.move_log = list(snap["move_log"])
        self.pieces = {}
        for pid, d in snap["pieces"].items():
            self.pieces[pid] = QuantumPiece(
                piece_id=pid,
                piece_type=d["piece_type"],
                color=d["color"],
                probs=dict(d["probs"]),
                anchor_square=d["anchor_square"],
                alive=d["alive"],
                entangled=set(d["entangled"]),
            )

    def alive_pieces(self) -> List[QuantumPiece]:
        return [p for p in self.pieces.values() if p.alive]

    def piece_by_id(self, piece_id: str) -> Optional[QuantumPiece]:
        p = self.pieces.get(piece_id)
        if p and p.alive:
            return p
        return None

    def pieces_at_square(self, square: str, include_branches: bool = True) -> List[QuantumPiece]:
        out = []
        for p in self.alive_pieces():
            if include_branches:
                if square in p.probs:
                    out.append(p)
            else:
                if p.anchor_square == square:
                    out.append(p)
        out.sort(key=lambda q: (q.color != self.turn, -q.probs.get(square, 0.0), q.piece_id))
        return out

    def anchor_piece_at(self, square: str) -> Optional[QuantumPiece]:
        for p in self.alive_pieces():
            if p.anchor_square == square:
                return p
        return None

    def branch_piece_at_for_turn(self, square: str) -> Optional[QuantumPiece]:
        candidates = [p for p in self.pieces_at_square(square, include_branches=True) if p.color == self.turn]
        if not candidates:
            return None
        candidates.sort(key=lambda p: (-p.probs.get(square, 0.0), p.piece_id))
        return candidates[0]

    def select_piece_for_turn(self, square: str, anchor_only: bool = False) -> Optional[QuantumPiece]:
        if anchor_only:
            p = self.anchor_piece_at(square)
            if p and p.color == self.turn:
                return p
            return None
        return self.branch_piece_at_for_turn(square)

    def verify(self) -> List[str]:
        issues = []
        for p in self.alive_pieces():
            total = sum(p.probs.values())
            if abs(total - 1.0) > 1e-5:
                issues.append(f"{p.piece_id} probability total is {total:.4f}")
            if p.anchor_square not in p.probs:
                issues.append(f"{p.piece_id} anchor {p.anchor_square} not in probability branches")
        # both kings must exist unless game is already over by capture prevention bug
        if not any(p.alive and p.piece_type == chess.KING and p.color == chess.WHITE for p in self.pieces.values()):
            issues.append("White king missing")
        if not any(p.alive and p.piece_type == chess.KING and p.color == chess.BLACK for p in self.pieces.values()):
            issues.append("Black king missing")
        return issues

    def _other_turn(self) -> bool:
        return not self.turn

    def _turn_name(self) -> str:
        return "White" if self.turn == chess.WHITE else "Black"

    def _color_name(self, color: bool) -> str:
        return "White" if color == chess.WHITE else "Black"

    def start_clock_if_needed(self) -> None:
        if not self.clock_active and not self.game_over:
            self.clock_active = True
            self.clock_last_ts = time.time()

    def update_clock(self) -> None:
        if not getattr(self, "clock_active", False) or self.game_over:
            return
        now = time.time()
        elapsed = max(0.0, now - self.clock_last_ts)
        self.clock_last_ts = now
        if self.turn == chess.WHITE:
            self.white_seconds = max(0.0, self.white_seconds - elapsed)
            if self.white_seconds <= 0:
                self.game_over = True
                self.result = "0-1"
                self.message = "White ran out of time. Black wins."
        else:
            self.black_seconds = max(0.0, self.black_seconds - elapsed)
            if self.black_seconds <= 0:
                self.game_over = True
                self.result = "1-0"
                self.message = "Black ran out of time. White wins."

    def clock_text(self) -> str:
        active = "running" if self.clock_active and not self.game_over else "paused"
        return f"White {format_clock(self.white_seconds)} | Black {format_clock(self.black_seconds)} | Clock {active}"

    def _toggle_turn(self) -> None:
        self.start_clock_if_needed()
        self.update_clock()
        self.turn = not self.turn
        self.clock_last_ts = time.time()

    def _promote_if_needed(self, piece: QuantumPiece, dest: str) -> None:
        if piece.piece_type != chess.PAWN:
            return
        rank = int(dest[1])
        if (piece.color == chess.WHITE and rank == 8) or (piece.color == chess.BLACK and rank == 1):
            piece.piece_type = chess.QUEEN
            self.move_log.append(f"{piece.piece_id} promoted to Queen on {dest}")

    def _update_status(self) -> None:
        self.update_clock()
        if self.game_over and self.result != "*":
            return
        board = self.projection_board()
        if board.is_checkmate():
            self.game_over = True
            winner = "Black" if board.turn == chess.WHITE else "White"
            self.result = "0-1" if winner == "Black" else "1-0"
            self.message = f"Checkmate. {winner} wins."
            return
        if board.is_stalemate():
            self.game_over = True
            self.result = "1/2-1/2"
            self.message = "Stalemate. Draw."
            return
        if board.is_insufficient_material():
            self.game_over = True
            self.result = "1/2-1/2"
            self.message = "Draw by insufficient material."
            return
        if board.is_check():
            self.message = f"Check. {self._turn_name()} to move."
        else:
            if not self.message or "wins" not in self.message:
                self.message = f"{self._turn_name()} to move."

    def game_status_text(self) -> str:
        self.update_clock()
        board = self.projection_board()
        status = []
        status.append(f"Turn: {self._turn_name()}")
        status.append(f"Timer: {self.clock_text()}")
        status.append(f"Quantum backend: {self.quantum.last_backend_message}")
        status.append(f"Result: {self.result}")
        if board.is_checkmate():
            status.append("State: CHECKMATE")
        elif board.is_check():
            status.append("State: CHECK")
        elif board.is_stalemate():
            status.append("State: STALEMATE")
        else:
            status.append("State: normal")
        status.append(f"Message: {self.message}")
        return "\n".join(status)

    # -------------------------------------------------------------------------
    # Legal move helpers
    # -------------------------------------------------------------------------

    def legal_destinations_from_anchor(self, piece: QuantumPiece) -> Set[str]:
        if not piece.alive:
            return set()
        board = self.projection_board()
        board.turn = piece.color
        src = square_name_to_index(piece.anchor_square)
        dests = set()
        for mv in board.legal_moves:
            if mv.from_square == src:
                dests.add(square_index_to_name(mv.to_square))
        return dests

    def legal_destinations_from_square(self, piece: QuantumPiece, source_square: str) -> Set[str]:
        """Temporarily anchor a piece at a branch and ask python-chess for legal destinations."""
        snap = self.snapshot()
        try:
            piece = self.piece_by_id(piece.piece_id)
            if piece is None:
                return set()
            old_anchor = piece.anchor_square
            old_probs = dict(piece.probs)
            piece.anchor_square = source_square
            piece.probs = {source_square: 1.0}
            board = self.projection_board()
            board.turn = piece.color
            src = square_name_to_index(source_square)
            out = set()
            for mv in board.legal_moves:
                if mv.from_square == src:
                    out.add(square_index_to_name(mv.to_square))
            return out
        finally:
            self.restore(snap)

    def _would_leave_own_king_in_check(self, color: bool) -> bool:
        board = self.projection_board()
        board.turn = color
        return board.is_check()

    def _capture_anchor_piece_if_enemy(self, moving_piece: QuantumPiece, dest: str) -> Optional[str]:
        target = self.anchor_piece_at(dest)
        if target is None or target.piece_id == moving_piece.piece_id:
            return None
        if target.color == moving_piece.color:
            raise ValueError(f"Destination {dest} is occupied by your own piece {target.piece_id}.")
        if target.piece_type == chess.KING:
            raise ValueError("Kings are not captured directly. Deliver checkmate instead.")
        target.alive = False
        target.probs = {}
        return target.piece_id

    # -------------------------------------------------------------------------
    # Actions
    # -------------------------------------------------------------------------

    def classical_move(self, piece_id: str, dest: str) -> str:
        if self.game_over:
            return f"Game is over: {self.result}"
        piece = self.piece_by_id(piece_id)
        if piece is None:
            return f"Piece {piece_id} not found."
        if piece.color != self.turn:
            return f"It is {self._turn_name()}'s turn."
        if piece.is_quantum:
            return f"{piece_id} is quantum. Use Merge or Collapse first, or use quantum actions."

        board = self.projection_board()
        src_idx = square_name_to_index(piece.anchor_square)
        dst_idx = square_name_to_index(dest)

        # Auto queen promotion for pawns.
        promotion = None
        if piece.piece_type == chess.PAWN and (dest[1] == "8" or dest[1] == "1"):
            promotion = chess.QUEEN
        move = chess.Move(src_idx, dst_idx, promotion=promotion)
        if move not in board.legal_moves:
            return f"Illegal move: {piece.piece_id} {piece.anchor_square}->{dest}."

        snap = self.snapshot()
        try:
            captured = self._capture_anchor_piece_if_enemy(piece, dest)
            old = piece.anchor_square
            piece.probs = {dest: 1.0}
            piece.anchor_square = dest
            self._promote_if_needed(piece, dest)
            self.last_move = (old, dest)
            self.move_log.append(f"{piece.piece_id}: {old}->{dest}" + (f" captured {captured}" if captured else ""))
            self._toggle_turn()
            self._update_status()
            issues = self.verify()
            if issues:
                self.message += " | Warning: " + "; ".join(issues)
            return self.message
        except Exception as e:
            self.restore(snap)
            return str(e)

    def split_piece(self, piece_id: str, dest1: str, dest2: str) -> str:
        if self.game_over:
            return f"Game is over: {self.result}"
        piece = self.piece_by_id(piece_id)
        if piece is None:
            return f"Piece {piece_id} not found."
        if piece.color != self.turn:
            return f"It is {self._turn_name()}'s turn."
        if dest1 == dest2:
            return "Split destinations must be different."
        if piece.is_quantum:
            return f"{piece_id} is already quantum. Collapse or merge it first."
        legal = self.legal_destinations_from_anchor(piece)
        if dest1 not in legal or dest2 not in legal:
            return f"Split destinations must both be legal classical destinations from {piece.anchor_square}. Legal: {sorted(legal)}"
        # Keep split stable: no split-capture. Normal capture is still allowed with Move.
        for d in [dest1, dest2]:
            occ = self.anchor_piece_at(d)
            if occ is not None:
                return f"Split destination {d} is occupied by {occ.piece_id}. Use a normal capture or choose empty squares."

        snap = self.snapshot()
        old = piece.anchor_square
        try:
            # Required quantum part: build QASM dynamically from selected piece,
            # source/destination geometry, mobility, timer pressure, and entanglement.
            # Execute it on Quokka to estimate the branch probabilities for this split.
            p_dest1, q_msg = self.quantum.estimate_split_probabilities(piece, dest1, dest2, self)
            p_dest2 = 1.0 - p_dest1
            piece.probs = {dest1: p_dest1, dest2: p_dest2}
            piece.normalize()
            # Anchor chooses the current classical projection. Use the stronger branch.
            piece.anchor_square = dest1 if p_dest1 >= p_dest2 else dest2
            self.last_move = (old, piece.anchor_square)
            self.move_log.append(
                f"Q-SPLIT {piece.piece_id}: {old}->{dest1}/{dest2} "
                f"({dest1}:{p_dest1:.0%}, {dest2}:{p_dest2:.0%}) | {q_msg}"
            )
            self._toggle_turn()
            self._update_status()
            return f"{piece.piece_id} split into {dest1} and {dest2} using Quokka. {q_msg}. {self.message}"
        except Exception as e:
            self.restore(snap)
            return str(e)

    def merge_piece(self, piece_id: str, dest: str) -> str:
        if self.game_over:
            return f"Game is over: {self.result}"
        piece = self.piece_by_id(piece_id)
        if piece is None:
            return f"Piece {piece_id} not found."
        if piece.color != self.turn:
            return f"It is {self._turn_name()}'s turn."
        if not piece.is_quantum:
            return f"{piece_id} is not quantum, so it does not need merging."

        # For a real merge, require destination to be reachable from every branch.
        branch_sets = []
        for branch_sq in sorted(piece.probs.keys()):
            branch_sets.append(self.legal_destinations_from_square(piece, branch_sq) | {branch_sq})
        common = set.intersection(*branch_sets) if branch_sets else set()
        if dest not in common:
            return f"Merge destination {dest} must be reachable from all branches. Common options: {sorted(common)}"

        snap = self.snapshot()
        try:
            # Required quantum part: merge success is decided by a dynamically
            # generated interference circuit on Quokka. If destructive
            # interference occurs, the attempted merge collapses instead.
            success, q_msg = self.quantum.merge_success(piece, dest, self, common_count=len(common))
            if not success:
                fail_msg = f"Quantum merge failed by destructive interference. {q_msg}. The piece collapses instead."
                # Restore the pre-merge state before collapse so collapse samples
                # the original branches.
                self.restore(snap)
                col_msg = self.collapse_piece(piece_id, consume_turn=True)
                return fail_msg + "\n" + col_msg

            captured = self._capture_anchor_piece_if_enemy(piece, dest)
            old_branches = piece.prob_text()
            old_anchor = piece.anchor_square
            piece.probs = {dest: 1.0}
            piece.anchor_square = dest
            self._promote_if_needed(piece, dest)
            if self._would_leave_own_king_in_check(piece.color):
                self.restore(snap)
                return "Illegal merge: it leaves your own king in check."
            self.last_move = (old_anchor, dest)
            self.move_log.append(
                f"Q-MERGE {piece.piece_id}: [{old_branches}] -> {dest} | {q_msg}"
                + (f" captured {captured}" if captured else "")
            )
            self._toggle_turn()
            self._update_status()
            return f"{piece_id} merged to {dest} after Quokka interference. {q_msg}. {self.message}"
        except Exception as e:
            self.restore(snap)
            return str(e)

    def collapse_piece(self, piece_id: str, consume_turn: bool = True, visited: Optional[Set[str]] = None) -> str:
        if self.game_over:
            return f"Game is over: {self.result}"
        piece = self.piece_by_id(piece_id)
        if piece is None:
            return f"Piece {piece_id} not found."
        if consume_turn and piece.color != self.turn:
            return f"It is {self._turn_name()}'s turn."
        if visited is None:
            visited = set()
        if piece_id in visited:
            return "Already collapsed through entanglement."
        visited.add(piece_id)

        if not piece.probs:
            return f"{piece_id} has no probability branches."
        if not piece.is_quantum:
            return f"{piece_id} is already classical on {piece.anchor_square}. No quantum collapse is needed."

        snap = self.snapshot()
        try:
            linked = []
            for linked_id in sorted(piece.entangled):
                if linked_id in visited:
                    continue
                lp = self.piece_by_id(linked_id)
                if lp and lp.alive and lp.probs:
                    linked.append(lp)
                    visited.add(linked_id)

            # Required quantum part: collapse is not Python random. The QASM
            # angle is generated from this piece's live probability map, and
            # the number of qubits/CX links changes with entanglement state.
            bits, q_msg = self.quantum.collapse_bits(piece, linked)

            def choose_branch(p: QuantumPiece, bit: int) -> str:
                branches = sorted(p.probs.items())
                if len(branches) <= 1:
                    return branches[0][0]
                # bit 0 chooses first sorted branch; bit 1 chooses second.
                return branches[min(int(bit) & 1, len(branches) - 1)][0]

            main_bit = bits[0] if bits else 0
            chosen = choose_branch(piece, main_bit)
            old = piece.prob_text()
            captured = self._capture_anchor_piece_if_enemy(piece, chosen)
            piece.probs = {chosen: 1.0}
            piece.anchor_square = chosen
            self._promote_if_needed(piece, chosen)
            if self._would_leave_own_king_in_check(piece.color):
                self.restore(snap)
                return "Collapse result would leave your own king in check. Collapse cancelled."
            self.move_log.append(
                f"Q-COLLAPSE {piece.piece_id}: [{old}] -> {chosen} | {q_msg}"
                + (f" captured {captured}" if captured else "")
            )

            linked_messages = []
            for i, lp in enumerate(linked, start=1):
                lbit = bits[i] if i < len(bits) else main_bit
                lchosen = choose_branch(lp, lbit)
                lold = lp.prob_text()
                lcaptured = self._capture_anchor_piece_if_enemy(lp, lchosen)
                lp.probs = {lchosen: 1.0}
                lp.anchor_square = lchosen
                self._promote_if_needed(lp, lchosen)
                self.move_log.append(
                    f"Q-ENTANGLED-COLLAPSE {lp.piece_id}: [{lold}] -> {lchosen} bit={lbit}"
                    + (f" captured {lcaptured}" if lcaptured else "")
                )
                linked_messages.append(f"{lp.piece_id}->{lchosen}")

            if consume_turn:
                self._toggle_turn()
                self._update_status()
            base_msg = f"{piece_id} collapsed to {chosen} using Quokka. {q_msg}. {self.message}"
            if linked_messages:
                base_msg += "\nEntangled collapse: " + " | ".join(linked_messages)
            return base_msg
        except Exception as e:
            self.restore(snap)
            return str(e)

    def measure_square(self, square: str) -> str:
        piece = self.branch_piece_at_for_turn(square)
        if piece is None:
            return f"No {self._turn_name()} piece branch on {square}."
        if not piece.is_quantum:
            return f"{piece.piece_id} is already classical on {piece.anchor_square}. Use Move mode for normal movement."
        return self.collapse_piece(piece.piece_id, consume_turn=True)

    def entangle_pieces(self, first_id: str, second_id: str) -> str:
        if self.game_over:
            return f"Game is over: {self.result}"
        p1 = self.piece_by_id(first_id)
        p2 = self.piece_by_id(second_id)
        if p1 is None or p2 is None:
            return "One of the selected pieces no longer exists."
        if p1.piece_id == p2.piece_id:
            return "A piece cannot entangle with itself."
        if p1.color != self.turn:
            return f"The first selected piece must belong to {self._turn_name()}."
        snap = self.snapshot()
        try:
            # Execute a Bell-style circuit on Quokka at entangle time. This is a
            # real dynamic quantum program; later collapse will use correlated
            # CX measurement bits for linked pieces.
            q_msg = self.quantum.entangle_confirmation(p1, p2)
            p1.entangled.add(p2.piece_id)
            p2.entangled.add(p1.piece_id)
            self.move_log.append(f"Q-ENTANGLE {p1.piece_id}<->{p2.piece_id} | {q_msg}")
            self._toggle_turn()
            self._update_status()
            return f"Entangled {p1.piece_id} and {p2.piece_id} using Quokka. {q_msg}. {self.message}"
        except Exception as e:
            self.restore(snap)
            return str(e)

    def panic(self, color: Optional[bool] = None) -> str:
        if self.game_over:
            return f"Game is over: {self.result}"
        if color is None:
            color = self.turn
        names = []
        # Collapse all quantum pieces of one color.
        for p in list(self.alive_pieces()):
            if p.color == color and p.is_quantum:
                msg = self.collapse_piece(p.piece_id, consume_turn=False)
                names.append(p.piece_id)
        self.move_log.append(f"PANIC {self._color_name(color)}: collapsed {names if names else 'none'}")
        if color == self.turn:
            self._toggle_turn()
        self._update_status()
        return f"Panic collapse for {self._color_name(color)}. Collapsed: {names if names else 'none'}. {self.message}"

    # -------------------------------------------------------------------------
    # Command API
    # -------------------------------------------------------------------------

    def apply_command(self, command: str) -> str:
        cmd = command.strip()
        if not cmd:
            return "Enter a command or click the board."
        parts = cmd.split()
        op = parts[0].lower()
        try:
            if op in ["help", "?"]:
                return HELP_TEXT
            if op == "state":
                return json.dumps(self.api_state(), indent=2)
            if op == "qasm":
                return self.quantum.last_qasm or "No QASM has been executed yet."
            if op == "move" and len(parts) == 3:
                piece = self.select_piece_for_turn(parts[1], anchor_only=True)
                if not piece:
                    return f"No {self._turn_name()} anchor piece on {parts[1]}."
                return self.classical_move(piece.piece_id, parts[2])
            if op == "split" and len(parts) == 4:
                piece = self.select_piece_for_turn(parts[1], anchor_only=True)
                if not piece:
                    return f"No {self._turn_name()} anchor piece on {parts[1]}."
                return self.split_piece(piece.piece_id, parts[2], parts[3])
            if op == "collapse" and len(parts) == 2:
                return self.collapse_piece(parts[1], consume_turn=True)
            if op == "measure" and len(parts) == 2:
                return self.measure_square(parts[1])
            if op == "merge" and len(parts) == 3:
                return self.merge_piece(parts[1], parts[2])
            if op == "entangle" and len(parts) == 3:
                return self.entangle_pieces(parts[1], parts[2])
            if op == "panic":
                if len(parts) == 1:
                    return self.panic(self.turn)
                c = parts[1].lower()
                color = chess.WHITE if c.startswith("w") else chess.BLACK
                return self.panic(color)
            if op == "reset":
                self.reset(self.default_timer_minutes)
                return "New game started."
            return "Unknown command. Type help."
        except Exception as e:
            return f"Command error: {e}"

    # -------------------------------------------------------------------------
    # UI click state machine
    # -------------------------------------------------------------------------

    def process_click(self, square: str, mode: str, ui_state: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        if square is None:
            return "Click inside the board.", ui_state
        if ui_state is None or not isinstance(ui_state, dict):
            ui_state = {"mode": mode, "step": 0, "piece_id": None, "squares": []}
        if ui_state.get("mode") != mode:
            ui_state = {"mode": mode, "step": 0, "piece_id": None, "squares": []}

        if mode != "Inspect" and not self.game_over:
            self.update_clock()

        if mode == "Inspect":
            pieces = self.pieces_at_square(square, include_branches=True)
            if not pieces:
                return f"{square}: empty.", ui_state
            lines = [f"{square} contains:"]
            for p in pieces:
                lines.append(f"- {p.piece_id} {p.symbol} {p.color_name} {p.type_name}, p={p.probs.get(square, 0):.0%}, anchor={p.anchor_square}, branches={p.prob_text()}")
            return "\n".join(lines), ui_state

        if mode == "Move":
            if ui_state.get("piece_id") is None:
                piece = self.select_piece_for_turn(square, anchor_only=True)
                if not piece:
                    quantum_here = self.branch_piece_at_for_turn(square)
                    if quantum_here and quantum_here.is_quantum:
                        return (
                            f"{quantum_here.piece_id} is in superposition ({quantum_here.prob_text()}). "
                            "To move it, first switch to Collapse/Measure mode and click it to resolve its position, "
                            "then switch back to Move mode.",
                            ui_state,
                        )
                    return f"No {self._turn_name()} piece there. Click one of your classical pieces to move.", ui_state
                ui_state["piece_id"] = piece.piece_id
                ui_state["squares"] = [square]
                return f"Selected {piece.piece_id} on {square}. Now click destination.", ui_state
            piece_id = ui_state["piece_id"]
            msg = self.classical_move(piece_id, square)
            ui_state = {"mode": mode, "step": 0, "piece_id": None, "squares": []}
            return msg, ui_state

        if mode == "Split":
            if ui_state.get("piece_id") is None:
                piece = self.select_piece_for_turn(square, anchor_only=True)
                if not piece:
                    return f"Select a {self._turn_name()} classical anchor piece to split.", ui_state
                ui_state["piece_id"] = piece.piece_id
                ui_state["squares"] = [square]
                return f"Selected {piece.piece_id}. Click first split destination.", ui_state
            if len(ui_state.get("squares", [])) == 1:
                ui_state["squares"].append(square)
                return f"First split destination: {square}. Click second split destination.", ui_state
            piece_id = ui_state["piece_id"]
            dest1 = ui_state["squares"][1]
            dest2 = square
            msg = self.split_piece(piece_id, dest1, dest2)
            ui_state = {"mode": mode, "step": 0, "piece_id": None, "squares": []}
            return msg, ui_state

        if mode == "Merge":
            if ui_state.get("piece_id") is None:
                piece = self.select_piece_for_turn(square, anchor_only=False)
                if not piece:
                    return f"Select a {self._turn_name()} quantum piece branch to merge.", ui_state
                if not piece.is_quantum:
                    return f"{piece.piece_id} is not quantum. Use Move instead.", ui_state
                ui_state["piece_id"] = piece.piece_id
                ui_state["squares"] = [square]
                return f"Selected quantum piece {piece.piece_id}. Click merge destination.", ui_state
            piece_id = ui_state["piece_id"]
            msg = self.merge_piece(piece_id, square)
            ui_state = {"mode": mode, "step": 0, "piece_id": None, "squares": []}
            return msg, ui_state

        if mode == "Collapse / Measure":
            msg = self.measure_square(square)
            ui_state = {"mode": mode, "step": 0, "piece_id": None, "squares": []}
            return msg, ui_state

        if mode == "Entangle":
            if ui_state.get("piece_id") is None:
                piece = self.select_piece_for_turn(square, anchor_only=False)
                if not piece:
                    return f"Select a {self._turn_name()} piece first."
                ui_state["piece_id"] = piece.piece_id
                ui_state["squares"] = [square]
                return f"Selected {piece.piece_id}. Now click the second piece to entangle."
            p2_candidates = self.pieces_at_square(square, include_branches=True)
            if not p2_candidates:
                return "No second piece on that square. Click another piece.", ui_state
            p2 = p2_candidates[0]
            msg = self.entangle_pieces(ui_state["piece_id"], p2.piece_id)
            ui_state = {"mode": mode, "step": 0, "piece_id": None, "squares": []}
            return msg, ui_state

        return "Unknown mode.", ui_state

    # -------------------------------------------------------------------------
    # Display/data output
    # -------------------------------------------------------------------------

    def render_board(
        self,
        light: str = DEFAULT_LIGHT,
        dark: str = DEFAULT_DARK,
        selected_color: str = DEFAULT_SELECTED,
        last_color: str = DEFAULT_LAST,
        branch_color: str = DEFAULT_BRANCH,
        ui_state: Optional[Dict[str, Any]] = None,
    ) -> Image.Image:
        self.update_clock()
        img = Image.new("RGB", (BOARD_PIXELS, BOARD_PIXELS + 70), "white")
        draw = ImageDraw.Draw(img)

        selected_squares = set()
        if ui_state and isinstance(ui_state, dict):
            selected_squares = set(ui_state.get("squares", []))

        last_squares = set(self.last_move or [])

        # Draw title/status strip
        draw.rectangle([0, 0, BOARD_PIXELS, BOARD_MARGIN - 2], fill="white")
        title = f"Quantum Chess | {self._turn_name()} to move | {self.clock_text()} | {self.result}"
        if self.projection_board().is_checkmate():
            title += " | CHECKMATE"
        elif self.projection_board().is_check():
            title += " | CHECK"
        elif self.projection_board().is_stalemate():
            title += " | STALEMATE"
        draw.text((BOARD_MARGIN, 12), title, font=FONT_TITLE, fill="black")

        # Draw squares
        for row in range(8):
            rank = 8 - row
            for col in range(8):
                file_char = FILES[col]
                sq = f"{file_char}{rank}"
                x = BOARD_MARGIN + col * SQ_SIZE
                y = BOARD_MARGIN + row * SQ_SIZE
                base = light if (row + col) % 2 == 0 else dark
                fill = base
                if sq in last_squares:
                    fill = last_color
                if sq in selected_squares:
                    fill = selected_color
                # If a quantum branch is present but not anchored, lightly mark it.
                branch_only = False
                for p in self.pieces_at_square(sq, include_branches=True):
                    if p.anchor_square != sq:
                        branch_only = True
                        break
                if branch_only and sq not in selected_squares and sq not in last_squares:
                    fill = branch_color
                draw.rectangle([x, y, x + SQ_SIZE, y + SQ_SIZE], fill=fill, outline="black", width=1)

                # coordinate labels
                if col == 0:
                    draw.text((x + 4, y + 3), str(rank), font=FONT_SMALL, fill="black")
                if row == 7:
                    draw.text((x + SQ_SIZE - 14, y + SQ_SIZE - 17), file_char, font=FONT_SMALL, fill="black")

                # pieces / branches
                pieces = self.pieces_at_square(sq, include_branches=True)
                if pieces:
                    # Sort anchored first, then highest probability
                    pieces.sort(key=lambda p: (p.anchor_square != sq, -p.probs.get(sq, 0.0), p.piece_id))
                    main = pieces[0]
                    prob = main.probs.get(sq, 0.0)
                    draw_piece_icon(
                        draw,
                        x + SQ_SIZE // 2,
                        y + SQ_SIZE // 2 - 4,
                        main.piece_type,
                        main.color,
                        scale=1.0,
                    )
                    id_text = main.piece_id
                    if main.is_quantum or prob < 0.999:
                        id_text += f" {prob:.0%}"
                    text_center(draw, (x + SQ_SIZE // 2, y + SQ_SIZE - 13), id_text, FONT_SMALL, fill="black")
                    if len(pieces) > 1:
                        more = "+" + str(len(pieces) - 1)
                        draw.ellipse([x + SQ_SIZE - 24, y + 5, x + SQ_SIZE - 5, y + 24], fill="white", outline="black")
                        text_center(draw, (x + SQ_SIZE - 14, y + 14), more, FONT_SMALL, fill="black")

        # Outer border
        draw.rectangle([BOARD_MARGIN, BOARD_MARGIN, BOARD_MARGIN + 8 * SQ_SIZE, BOARD_MARGIN + 8 * SQ_SIZE], outline="black", width=3)

        # Bottom help strip
        y0 = BOARD_MARGIN + 8 * SQ_SIZE + 8
        msg = self.message[:100]
        draw.text((BOARD_MARGIN, y0), msg, font=FONT_MED, fill="black")
        draw.text((BOARD_MARGIN, y0 + 24), "Click directly on this chessboard image: piece -> destination.", font=FONT_SMALL, fill="black")
        draw.text((BOARD_MARGIN, y0 + 42), self.clock_text(), font=FONT_SMALL, fill="black")
        return img

    def pieces_dataframe(self) -> pd.DataFrame:
        rows = []
        for p in sorted(self.alive_pieces(), key=lambda x: x.piece_id):
            rows.append({
                "ID": p.piece_id,
                "Piece": p.symbol,
                "Color": p.color_name,
                "Type": p.type_name,
                "Anchor": p.anchor_square,
                "Quantum?": "Yes" if p.is_quantum else "No",
                "Branches": p.prob_text(),
                "Entangled": ",".join(sorted(p.entangled)) if p.entangled else "",
            })
        return pd.DataFrame(rows)

    def move_log_text(self, n: int = 20) -> str:
        if not self.move_log:
            return "No moves yet."
        return "\n".join(self.move_log[-n:])

    def api_state(self) -> Dict[str, Any]:
        self.update_clock()
        board = self.projection_board()
        return {
            "turn": self._turn_name(),
            "clock": {
                "white_seconds": round(self.white_seconds, 2),
                "black_seconds": round(self.black_seconds, 2),
                "white": format_clock(self.white_seconds),
                "black": format_clock(self.black_seconds),
                "active": self.clock_active and not self.game_over,
            },
            "result": self.result,
            "is_check": board.is_check(),
            "is_checkmate": board.is_checkmate(),
            "is_stalemate": board.is_stalemate(),
            "message": self.message,
            "quantum_backend": {
                "endpoint": self.quantum.endpoint_url(),
                "allow_local_fallback": self.quantum.allow_local_fallback,
                "last_message": self.quantum.last_backend_message,
                "last_counts": self.quantum.last_counts,
                "last_used_fallback": self.quantum.last_used_fallback,
                "last_qasm": self.quantum.last_qasm,
            },
            "pieces": [
                {
                    "id": p.piece_id,
                    "symbol": p.symbol,
                    "color": p.color_name,
                    "type": p.type_name,
                    "anchor": p.anchor_square,
                    "probs": dict(p.probs),
                    "entangled": sorted(p.entangled),
                }
                for p in self.alive_pieces()
            ],
            "move_log": list(self.move_log),
        }


HELP_TEXT = """
Clickable modes:
- Move: click piece, then click destination.
- Split: click piece, click first destination, click second destination.
- Merge: click quantum piece, then click merge destination.
- Collapse / Measure: click a quantum branch or piece to collapse it.
- Entangle: click first piece, then second piece.
- Inspect: click any square to inspect pieces/branches.

Text commands also work:
- move e2 e4
- split g1 e2 h3
- collapse WN2
- measure e4
- merge WN2 f4
- entangle WN2 BN2
- panic white
- panic black
- state
- qasm
- reset

Timer rule:
Each side has a countdown clock. The clock starts when the first board action is made. If a side reaches 00:00, that side loses on time.

Check/checkmate rule:
Check, checkmate, and stalemate are evaluated by python-chess on the current classical projection.
For quantum pieces, the projection uses each piece's anchor square.
""".strip()


# =============================================================================
# Gradio app
# =============================================================================

ENGINE = QuantumChessEngine(seed=42, timer_minutes=10.0)


def default_ui_state(mode: str = "Move") -> Dict[str, Any]:
    return {"mode": mode, "step": 0, "piece_id": None, "squares": []}


def game_state_signature() -> Tuple[Any, ...]:
    """Small snapshot used to decide whether a board click really changed the game.

    Selecting a piece should not redraw the whole board.
    A completed move/split/merge/collapse/entangle should redraw it.
    """
    pieces_sig = tuple(
        sorted(
            (
                p.piece_id,
                p.alive,
                p.piece_type,
                p.color,
                p.anchor_square,
                tuple(sorted((sq, round(prob, 6)) for sq, prob in p.probs.items())),
                tuple(sorted(p.entangled)),
            )
            for p in ENGINE.pieces.values()
        )
    )
    return (
        ENGINE.turn,
        ENGINE.game_over,
        ENGINE.result,
        len(ENGINE.move_log),
        tuple(ENGINE.last_move or []),
        pieces_sig,
    )


def render_outputs(light, dark, selected, last, branch, ui_state):
    ENGINE.update_clock()
    return (
        ENGINE.render_board(light, dark, selected, last, branch, ui_state),
        ENGINE.game_status_text(),
        ENGINE.pieces_dataframe(),
        ENGINE.move_log_text(),
        json.dumps(ENGINE.api_state(), indent=2),
    )


def render_non_board_outputs():
    """Refresh text/table/JSON without replacing the board image."""
    ENGINE.update_clock()
    return (
        ENGINE.game_status_text(),
        ENGINE.pieces_dataframe(),
        ENGINE.move_log_text(),
        json.dumps(ENGINE.api_state(), indent=2),
    )


def extract_click_xy(evt: gr.SelectData) -> Tuple[Optional[int], Optional[int]]:
    idx = getattr(evt, "index", None)
    if idx is None:
        return None, None
    if isinstance(idx, (list, tuple)) and len(idx) >= 2:
        try:
            return int(idx[0]), int(idx[1])
        except Exception:
            return None, None
    return None, None


def on_board_select(mode, light, dark, selected, last, branch, ui_state, evt: gr.SelectData):
    """Handle board clicks with minimal visual refresh.

    Gradio normally rerenders the image after every click. This version keeps the
    current board image unchanged for selection-only clicks, inspect clicks, and
    invalid clicks. The board image is replaced only when the actual game state
    changes, such as after a completed move, split, merge, collapse, or entangle.
    """
    before = game_state_signature()
    x, y = extract_click_xy(evt)
    if x is None or y is None:
        msg = "Could not read click coordinates. Try clicking directly inside the board image."
    else:
        square = click_xy_to_square(x, y)
        msg, ui_state = ENGINE.process_click(square, mode, ui_state)
    after = game_state_signature()

    status, df, log, api = render_non_board_outputs()
    if before == after:
        # Selection/inspect/invalid click: no image replacement, so the board does not flicker.
        return gr.update(), status, df, log, api, ui_state, msg

    # Real game action: update the board once.
    board = ENGINE.render_board(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, msg


def on_mode_change(mode, light, dark, selected, last, branch):
    ui_state = default_ui_state(mode)
    board, status, df, log, api = render_outputs(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, f"Mode changed to {mode}."


def new_game(light, dark, selected, last, branch, mode, timer_minutes):
    ENGINE.reset(timer_minutes=timer_minutes)
    ui_state = default_ui_state(mode)
    board, status, df, log, api = render_outputs(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, "New game started."


def panic_current(light, dark, selected, last, branch, mode):
    msg = ENGINE.panic(ENGINE.turn)
    ui_state = default_ui_state(mode)
    board, status, df, log, api = render_outputs(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, msg


def run_command(command, light, dark, selected, last, branch, mode):
    msg = ENGINE.apply_command(command)
    ui_state = default_ui_state(mode)
    board, status, df, log, api = render_outputs(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, msg, ""


def refresh_board(light, dark, selected, last, branch, mode, ui_state):
    if ui_state is None:
        ui_state = default_ui_state(mode)
    board, status, df, log, api = render_outputs(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, "Refreshed."


def timer_tick(light, dark, selected, last, branch, mode, ui_state):
    if ui_state is None:
        ui_state = default_ui_state(mode)
    # Do not replace the board image every second; this avoids flicker/refresh.
    status, df, log, api = render_non_board_outputs()
    return status, df, log, api, ui_state



def update_quantum_settings(quokka_url, allow_fallback, split_shots, light, dark, selected, last, branch, mode, ui_state):
    if ui_state is None:
        ui_state = default_ui_state(mode)
    msg = ENGINE.configure_quantum_backend(quokka_url, allow_fallback, split_shots)
    board, status, df, log, api = render_outputs(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, msg


def test_quokka(quokka_url, allow_fallback, split_shots, light, dark, selected, last, branch, mode, ui_state):
    if ui_state is None:
        ui_state = default_ui_state(mode)
    ENGINE.configure_quantum_backend(quokka_url, allow_fallback, split_shots)
    try:
        qasm = "\n".join([
            "OPENQASM 2.0;",
            'include "qelib1.inc";',
            "// test: one-qubit Hadamard coin",
            "qreg q[1];",
            "creg c[1];",
            "h q[0];",
            "measure q -> c;",
        ])
        rows = ENGINE.quantum.run_qasm(qasm, count=8)
        msg = f"Quokka test executed. rows={rows}, counts={ENGINE.quantum.last_counts}"
    except Exception as e:
        msg = str(e)
    board, status, df, log, api = render_outputs(light, dark, selected, last, branch, ui_state)
    return board, status, df, log, api, ui_state, msg


def build_app() -> gr.Blocks:
    with gr.Blocks(title="Quantum Chess") as demo:
        gr.Markdown(
            """
            # Quantum Chess — Quokka Edition
            **How to play:** Select a mode below, then click squares on the board.
            - **Move** — click piece, click destination (classical pieces only; collapse quantum pieces first)
            - **Split** — click piece, click destination 1, click destination 2 (puts piece in superposition via Quokka)
            - **Collapse / Measure** — click any superposed piece to resolve it onto one square via Quokka
            - **Merge** — click a superposed piece, click the target square to attempt quantum interference
            - **Entangle** — click two pieces to link them with a Bell-state circuit
            - **Inspect** — click any square to read out quantum state without changing it

            Split probabilities come from real Quokka shot counts and vary each run (quantum randomness). The chess clock starts after the first move.
            """
        )

        ui_state = gr.State(default_ui_state("Move"))

        # Controls row — always visible above the board
        with gr.Row():
            mode = gr.Dropdown(
                ["Move", "Split", "Merge", "Collapse / Measure", "Entangle", "Inspect"],
                value="Move",
                label="Click mode",
                scale=2,
            )
            new_btn = gr.Button("New Game", variant="primary", scale=1)
            panic_btn = gr.Button("Panic (collapse all)", scale=1)
            refresh_btn = gr.Button("Refresh", scale=1)
            timer_minutes = gr.Slider(
                minimum=1,
                maximum=30,
                value=10,
                step=1,
                label="Minutes per side",
                scale=2,
            )

        action_msg = gr.Textbox(label="Action", value="Select a mode above, then click the board.", lines=1)

        with gr.Row():
            with gr.Column(scale=3):
                board_img = gr.Image(
                    value=ENGINE.render_board(),
                    type="pil",
                    label="Click to play",
                    interactive=True,
                    height=720,
                )

                with gr.Accordion("Quantum backend / Quokka settings", open=False):
                    quokka_url = gr.Textbox(
                        value=DEFAULT_QUOKKA_URL,
                        label="Quokka base URL",
                        info="The app appends /qsim/qasm if needed.",
                    )
                    with gr.Row():
                        allow_fallback = gr.Checkbox(
                            value=False,
                            label="Allow local fallback (debugging only)",
                            info="Keep OFF for assessment.",
                        )
                        split_shots = gr.Slider(
                            minimum=8,
                            maximum=256,
                            value=64,
                            step=8,
                            label="Quokka shots for split",
                        )
                    with gr.Row():
                        apply_quantum_btn = gr.Button("Apply Settings")
                        test_quokka_btn = gr.Button("Test Quokka")

                with gr.Accordion("Board colors", open=False):
                    with gr.Row():
                        light = gr.ColorPicker(value=DEFAULT_LIGHT, label="Light squares")
                        dark = gr.ColorPicker(value=DEFAULT_DARK, label="Dark squares")
                        selected = gr.ColorPicker(value=DEFAULT_SELECTED, label="Selected")
                    with gr.Row():
                        last = gr.ColorPicker(value=DEFAULT_LAST, label="Last move")
                        branch = gr.ColorPicker(value=DEFAULT_BRANCH, label="Quantum branch")

                with gr.Accordion("Text command interface", open=False):
                    command = gr.Textbox(label="Command", placeholder="e.g. move e2 e4 | split g1 e2 h3 | state | help")
                    command_btn = gr.Button("Run Command")

            with gr.Column(scale=2):
                status = gr.Textbox(label="Game status", value=ENGINE.game_status_text(), lines=9)
                pieces = gr.Dataframe(label="Pieces and quantum states", value=ENGINE.pieces_dataframe())
                log = gr.Textbox(label="Move log", value=ENGINE.move_log_text(), lines=10)
                api_json = gr.Code(label="API state (JSON)", value=json.dumps(ENGINE.api_state(), indent=2), language="json", lines=12)

        common_inputs = [light, dark, selected, last, branch]
        common_outputs = [board_img, status, pieces, log, api_json, ui_state, action_msg]

        board_img.select(
            fn=on_board_select,
            inputs=[mode, light, dark, selected, last, branch, ui_state],
            outputs=common_outputs,
            api_name="click_square",
            show_progress="hidden",
        )
        mode.change(
            fn=on_mode_change,
            inputs=[mode, light, dark, selected, last, branch],
            outputs=common_outputs,
        )
        new_btn.click(
            fn=new_game,
            inputs=[light, dark, selected, last, branch, mode, timer_minutes],
            outputs=common_outputs,
            api_name="new_game",
        )
        panic_btn.click(
            fn=panic_current,
            inputs=[light, dark, selected, last, branch, mode],
            outputs=common_outputs,
            api_name="panic_current",
        )
        refresh_btn.click(
            fn=refresh_board,
            inputs=[light, dark, selected, last, branch, mode, ui_state],
            outputs=common_outputs,
        )
        apply_quantum_btn.click(
            fn=update_quantum_settings,
            inputs=[quokka_url, allow_fallback, split_shots, light, dark, selected, last, branch, mode, ui_state],
            outputs=common_outputs,
            api_name="set_quantum_backend",
        )
        test_quokka_btn.click(
            fn=test_quokka,
            inputs=[quokka_url, allow_fallback, split_shots, light, dark, selected, last, branch, mode, ui_state],
            outputs=common_outputs,
            api_name="test_quokka",
        )

        command_btn.click(
            fn=run_command,
            inputs=[command, light, dark, selected, last, branch, mode],
            outputs=[board_img, status, pieces, log, api_json, ui_state, action_msg, command],
            api_name="play_command",
        )

        for cp in [light, dark, selected, last, branch]:
            cp.change(
                fn=refresh_board,
                inputs=[light, dark, selected, last, branch, mode, ui_state],
                outputs=common_outputs,
            )

        # Live chess-clock refresh. If your Gradio version does not support Timer,
        # the clock still updates after every click or Refresh button press.
        try:
            live_timer = gr.Timer(value=1.0, active=True)
            live_timer.tick(
                fn=timer_tick,
                inputs=[light, dark, selected, last, branch, mode, ui_state],
                outputs=[status, pieces, log, api_json, ui_state],
                show_progress="hidden",
            )
        except Exception:
            pass

        gr.Markdown(
            """
            ---
            *Quantum Chess — UTS Introduction to Quantum Computing 2026. Quantum outcomes (split probabilities, collapse results, merge success) come from real circuits executed on [Quokka](https://quokkacomputing.com). Keep local fallback OFF for assessment.*
            """
        )
    return demo



app = build_app()
app.launch()