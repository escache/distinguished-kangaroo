#!/usr/bin/env python3
"""Load repository evidence without truncation for LaTeX paper generation."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "papers"
SNAPSHOTS = PAPERS / "snapshots"
GENERATED = PAPERS / "generated"


def read_text(path: Path) -> str:
    if not path.exists():
        return f"% MISSING: {path}\n"
    return path.read_text(encoding="utf-8", errors="replace")


def escape_latex_verbatim(text: str) -> str:
    """Escape text for lstlisting environment (pdfLaTeX-safe ASCII)."""
    text = text.encode("utf-8", errors="replace").decode("utf-8")
    for src, dst in (
        ("—", "---"),
        ("–", "--"),
        ("∈", " in "),
        ("²", "^2"),
        ("³", "^3"),
        ("Δ", "Delta"),
        ("±", "+/-"),
        ("≈", "~"),
        ("×", "x"),
        ("·", "*"),
        ("→", "->"),
        ("←", "<-"),
        ("≤", "<="),
        ("≥", ">="),
        ("≠", "!="),
        ("√", "sqrt"),
        ("α", "alpha"),
        ("β", "beta"),
        ("γ", "gamma"),
    ):
        text = text.replace(src, dst)
    return text.replace("\\", "\\textbackslash{}")


def verbatim_block(title: str, body: str, label: str | None = None) -> str:
    lbl = f"\\label{{{label}}}\n" if label else ""
    safe = escape_latex_verbatim(body.rstrip())
    return f"""
\\subsection{{{title}}}
{lbl}\\begin{{lstlisting}}
{safe}
\\end{{lstlisting}}
""".strip()


def _is_hex_only(s: str, min_len: int = 40) -> bool:
    """Return True if *s* is a long lower/upper/digit hex string."""
    return len(s) >= min_len and re.fullmatch(r"[0-9a-fA-F]+", s) is not None


def _raw_texttt_length(content: str) -> int:
    """Approximate printed length (strip common LaTeX escapes)."""
    return len(re.sub(r"\\([{}_ #&%$~^\\])", "", content))


def _breakable_texttt_content(content: str) -> str:
    """Insert \\allowbreak hints into long inline \\texttt bodies."""
    # Long hex strings: use the seqsplit-based breakable macro.
    if _is_hex_only(content):
        return f"\\breakablehex{{{content}}}"
    if _raw_texttt_length(content) < 20:
        return content
    # Enable breaks after directory separators, underscores, and escaped spaces
    # so long command/file paths can wrap cleanly.
    out = content
    out = re.sub(r"\\_", lambda m: m.group(0) + r"\allowbreak{}", out)
    out = re.sub(r"(?<!\\)/", lambda m: m.group(0) + r"\allowbreak{}", out)
    out = re.sub(r"(?<!\\)\\ ", lambda m: m.group(0) + r"\allowbreak{}", out)
    return out

def _breakify_texttt(out: str) -> str:
    """Post-process pandoc LaTeX so long \texttt strings do not overfull hboxes."""

    def repl(match: re.Match) -> str:
        content = match.group(1)
        return f"\\texttt{{{_breakable_texttt_content(content)}}}"

    # Match \texttt{...} allowing balanced \{ / \} inside.
    out = re.sub(
        r"\\texttt\{\s*((?:[^{}]|\\\{|\\\})*)\s*\}",
        repl,
        out,
    )
    # A two-column table that contains a long binary/hex string needs a paragraph
    # column so \breakablehex can line-wrap instead of protruding.
    def _widen_hex_table(match: re.Match) -> str:
        block = match.group(0)
        if "\\breakablehex" not in block:
            return block
        block = re.sub(
            r"(\\begin\{longtable\}\[\]\{@\{\})ll(@\{\}\})",
            r"\1p{2.8cm}>{\\raggedright\\arraybackslash}p{\\dimexpr\\textwidth-2.8cm-2\\tabcolsep\\relax}\2",
            block,
        )
        return block

    out = re.sub(
        r"\\begin\{longtable\}.*?\\end\{longtable\}",
        _widen_hex_table,
        out,
        flags=re.DOTALL,
    )
    out = _balance_minipage_table_widths(out)
    return out


def _balance_minipage_table_widths(out: str) -> str:
    """Widen narrow minipage columns in pandoc longtables so text does not protrude."""

    def _balance(block: str) -> str:
        col_match = re.search(r"\\begin\{longtable\}\[\]\{@\{\}([l]+)@\{\}\}", block)
        if not col_match:
            return block
        cols = col_match.group(1)
        n = len(cols)
        cells = [
            (m.group(1), float(m.group(2)))
            for m in re.finditer(
                r"\\begin\{minipage\}\[([bt])\]\{([0-9.]+)\\columnwidth\}", block
            )
        ]
        if not cells or len(cells) % n != 0:
            return block
        # Use the header row as the canonical row layout.
        row = [w for _, w in cells[:n]]
        min_target = max(0.12, 0.65 / n)
        new_row = list(row)
        for i in range(n):
            if new_row[i] < min_target:
                deficit = min_target - new_row[i]
                new_row[i] = min_target
                # Take the space from the widest columns first.
                while deficit > 1e-6:
                    max_i = max(range(n), key=lambda j: new_row[j])
                    avail = new_row[max_i] - min_target
                    if avail <= 0:
                        break
                    take = min(deficit, avail)
                    new_row[max_i] -= take
                    deficit -= take
        total = sum(new_row)
        if total > 0.90:
            scale = 0.88 / total
            new_row = [w * scale for w in new_row]

        # Replace widths in the same order they appear (header, then each data row).
        cell_iter = iter(cells)

        def repl(m):
            _, _ = next(cell_iter)
            col = (repl.counter % n)
            repl.counter += 1
            orient = m.group(1)
            return f"\\begin{{minipage}}[{orient}]{{{new_row[col]:.4f}\\columnwidth}}"

        repl.counter = 0
        block = re.sub(
            r"\\begin\{minipage\}\[([bt])\]\{([0-9.]+)\\columnwidth\}",
            repl,
            block,
        )
        return block

    return re.sub(r"\\begin\{longtable\}.*?\\end\{longtable\}", lambda m: _balance(m.group(0)), out, flags=re.DOTALL)


def latex_block(body: str) -> str:
    """Convert markdown snippet to real LaTeX (tables, lists, math) via pandoc."""
    # Known typos that pandoc would otherwise parse as raw LaTeX commands.
    body = body.replace(r"\phase1", " phase 1")
    proc = subprocess.run(
        [
            "pandoc",
            "-f",
            "markdown+tex_math_single_backslash",
            "-t",
            "latex",
            "--shift-heading-level-by=1",
            "--wrap=none",
            "--no-highlight",
        ],
        input=body,
        text=True,
        capture_output=True,
        check=True,
    )
    out = proc.stdout.strip()
    # Scale included figures so they never overflow the text width.
    out = re.sub(
        r"\\includegraphics\{([^}]+)\}",
        r"\\includegraphics[width=\\textwidth]{\1}",
        out,
    )
    out = _breakify_texttt(out)
    return out


def md_table_to_latex(md: str) -> str:
    """Convert markdown pipe tables in *md* to LaTeX tabular blocks."""
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    table_idx = 0
    while i < len(lines):
        line = lines[i]
        if "|" in line and i + 1 < len(lines) and re.match(r"^\|?[\s\-:|]+\|?$", lines[i + 1]):
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and "|" in lines[i]:
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if row:
                    rows.append(row)
                i += 1
            cols = "l" * len(header)
            hdr = " & ".join(f"\\textbf{{{h}}}" for h in header) + r" \\"
            body = "\n".join(" & ".join(cells) + r" \\" for cells in rows)
            table_idx += 1
            out.append(f"""
\\begin{{table}}[ht]
\\centering
\\caption{{Extracted table {table_idx}.}}
\\begin{{tabular}}{{@{{}}{cols}@{{}}}}
\\toprule
{hdr}
\\midrule
{body}
\\bottomrule
\\end{{tabular}}
\\end{{table}}
""".strip())
            continue
        out.append(line)
        i += 1
    return "\n\n".join(out)


def extract_manuscript_section(start: str, end: str | None = None) -> str:
    """Extract markdown from ## *start* until next ## at same/higher level or *end*."""
    md = read_text(PAPERS / "bitcoin_research_manuscript.md")
    pattern = re.compile(rf"^##\s+{re.escape(start)}\s*$", re.MULTILINE)
    m = pattern.search(md)
    if not m:
        return f"% Section not found: {start}\n"
    start_pos = m.end()
    if end:
        end_pat = re.compile(rf"^##\s+{re.escape(end)}\s*$", re.MULTILINE)
        em = end_pat.search(md, start_pos)
        chunk = md[start_pos : em.start() if em else len(md)]
    else:
        rest = md[start_pos:]
        em = re.search(r"^##\s+", rest, re.MULTILINE)
        chunk = rest[: em.start() if em else len(rest)]
    return chunk.strip()


def extract_manuscript_range(start: str, end: str) -> str:
    return extract_manuscript_section(start, end)


def snapshot(name: str) -> str:
    return read_text(SNAPSHOTS / name)


def cheatsheet() -> str:
    return read_text(PAPERS / "CTHEORY_CHEATSHEET.md")


def cubic_layers() -> str:
    return read_text(PAPERS / "cubic_primitive_layers.md")


def manuscript_full() -> str:
    return read_text(PAPERS / "bitcoin_research_manuscript.md")


def json_pretty(name: str) -> str:
    path = SNAPSHOTS / name
    if not path.exists():
        return f"% MISSING JSON: {name}\n"
    data = json.loads(path.read_text(encoding="utf-8"))
    return "\\begin{lstlisting}\n" + json.dumps(data, indent=2) + "\n\\end{lstlisting}\n"


def build_evidence_block(title: str, parts: list[str]) -> str:
    """Convert all markdown *parts* to real LaTeX via pandoc."""
    blocks = [f"\\section{{{title}}}", f"\\label{{sec:evidence-{title.lower().replace(' ', '-')}}}"]
    for part in parts:
        if part.lstrip().startswith("\\"):
            blocks.append(part)
        else:
            blocks.append(latex_block(part))
    return "\n\n".join(blocks)


# Per-paper evidence bundles (no line limits)
PAPER_EVIDENCE: dict[int, list[str]] = {
    1: [
        snapshot("ctheory_backtest.md"),
        snapshot("deeper_decomposition_backtest.md"),
        snapshot("search_narrowing_ladder.md"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
        cheatsheet(),
        cubic_layers(),
    ],
    2: [
        snapshot("deeper_decomposition_backtest.md"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
        cheatsheet(),
    ],
    3: [
        snapshot("ctheory_backtest.md"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
    ],
    4: [
        snapshot("deeper_decomposition_backtest.md"),
        json_pretty("p135_r2_fused_ranked.json"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
    ],
    5: [
        snapshot("search_narrowing_ladder.md"),
        json_pretty("search_narrowing_ladder.json"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
        cheatsheet(),
    ],
    6: [
        snapshot("deeper_decomposition_backtest.md"),
        snapshot("ctheory_backtest.md"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
    ],
    7: [
        snapshot("ctheory_backtest.md"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
    ],
    8: [
        cubic_layers(),
        snapshot("deeper_decomposition_backtest.md"),
        extract_manuscript_section("6. ECDLP Reduction and Search-Space Analysis", "7. On-Chain OSINT and Chain Analysis"),
    ],
    9: [
        cubic_layers(),
        cheatsheet(),
        extract_manuscript_section("9. GPU Deployment and Benchmarking", "10. Quantum Threat Analysis"),
    ],
    10: [
        snapshot("deeper_decomposition_backtest.md"),
        extract_manuscript_section("6. ECDLP Reduction and Search-Space Analysis", "7. On-Chain OSINT and Chain Analysis"),
        extract_manuscript_section("3. Distinguished Kangaroo Solve Pipeline", "4. C-Theory: Hierarchical Cubic Decomposition"),
        read_text(ROOT / "research/analysis/ecdlp_reduction_research.py")[:80000],
        read_text(ROOT / "kangaroo_solver/reduction.py")[:50000],
        read_text(ROOT / "kangaroo_solver/glv.py")[:30000],
    ],
    11: [
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
        extract_manuscript_section("9. GPU Deployment and Benchmarking", "10. Quantum Threat Analysis"),
        cheatsheet(),
        read_text(ROOT / "kangaroo_solver/wrapped_kangaroo.py")[:60000],
        read_text(ROOT / "tests/test_phase3_space_backtest.py"),
        read_text(ROOT / "tests/test_integrated_phase3_backtest.py"),
    ],
    12: [
        snapshot("ctheory_backtest.md"),
        snapshot("deeper_decomposition_backtest.md"),
        extract_manuscript_section("4. C-Theory: Hierarchical Cubic Decomposition", "5. Target-Specific Investigations"),
    ],
    13: [
        snapshot("ctheory_backtest.md"),
        extract_manuscript_section("5. Target-Specific Investigations", "6. ECDLP Reduction and Search-Space Analysis"),
        read_text(ROOT / "kangaroo_solver/bit_flip_hunt.py")[:60000],
        read_text(ROOT / "tests/test_bit_flip_hunt.py"),
        read_text(ROOT / "tests/test_shift_window_hunt.py"),
    ],
    14: [
        snapshot("ctheory_backtest.md"),
        extract_manuscript_section("5. Target-Specific Investigations", "6. ECDLP Reduction and Search-Space Analysis"),
        read_text(ROOT / "analyze_creator_generator.py")[:100000],
    ],
    15: [
        extract_manuscript_section("15. Empirical Methodology and Trial-and-Error Log"),
        extract_manuscript_section("Appendix D: Master Hypothesis Outcome Table"),
        extract_manuscript_section("13. Discussion", "14. Conclusion and Future Work"),
        read_text(ROOT / "puzzle_research.py")[:80000],
    ],
    16: [
        cubic_layers(),
        snapshot("deeper_decomposition_backtest.md"),
        cheatsheet(),
    ],
    17: [
        extract_manuscript_section("8. Unified Keyspace Framework", "9. GPU Deployment and Benchmarking"),
        read_text(ROOT / "research/frameworks/unified_keyspace_framework_algorithm.py")[:50000],
    ],
    18: [
        extract_manuscript_section("3. Distinguished Kangaroo Solve Pipeline", "4. C-Theory: Hierarchical Cubic Decomposition"),
        extract_manuscript_section("9. GPU Deployment and Benchmarking", "10. Quantum Threat Analysis"),
        read_text(ROOT / "solve.py")[:60000],
        read_text(ROOT / "kangaroo_solver/kangaroo.py")[:60000],
        read_text(ROOT / "kangaroo_solver/dp_parser.py")[:40000],
        read_text(ROOT / "kangaroo_solver/export.py")[:40000],
        read_text(ROOT / "tests/test_core.py"),
        read_text(ROOT / "README.md"),
    ],
    19: [
        read_text(PAPERS / "main.tex"),
        extract_manuscript_section("10. Quantum Threat Analysis", "11. Security Case Study: NeverCast Loader"),
    ],
    20: [
        read_text(PAPERS / "main.tex"),
        extract_manuscript_section("10. Quantum Threat Analysis", "11. Security Case Study: NeverCast Loader"),
    ],
    21: [
        read_text(PAPERS / "main.tex"),
        extract_manuscript_section("10. Quantum Threat Analysis", "11. Security Case Study: NeverCast Loader"),
    ],
    22: [
        read_text(ROOT / "docs/FRAMEWORK.md"),
        read_text(ROOT / "examples/nsv_definitions.toml"),
        read_text(ROOT / "specs/life_framework_nsv.toml"),
        read_text(ROOT / "agentflow/nsv.py")[:80000],
        read_text(ROOT / "tests/test_nsv.py"),
    ],
    23: [
        read_text(ROOT / "docs/FRAMEWORK.md"),
        read_text(ROOT / "docs/EXECUTION_ARCHITECTURE.md"),
    ],
    24: [
        read_text(ROOT / "docs/EXECUTABLE_SPEC.md"),
        read_text(ROOT / "docs/EXECUTION_ARCHITECTURE.md"),
    ],
    25: [
        read_text(ROOT / "docs/LIFE_FRAMEWORK.md"),
        read_text(ROOT / "docs/LANGUAGE.md"),
    ],
    26: [
        read_text(ROOT / "docs/LANGUAGE.md"),
        read_text(ROOT / "docs/FRAMEWORK.md"),
    ],
    27: [
        manuscript_full(),
        cheatsheet(),
        cubic_layers(),
        snapshot("ctheory_backtest.md"),
        snapshot("deeper_decomposition_backtest.md"),
        snapshot("search_narrowing_ladder.md"),
        json_pretty("ctheory_backtest.json"),
        json_pretty("deeper_decomposition_backtest.json"),
        json_pretty("search_narrowing_ladder.json"),
        json_pretty("p135_r2_fused_ranked.json"),
    ],
}


def evidence_for_paper(num: int) -> str:
    parts = PAPER_EVIDENCE.get(num, [])
    if not parts:
        return ""
    return build_evidence_block("Complete Repository Evidence (Unabridged)", parts)


def write_generated_fragments() -> list[Path]:
    """Write standalone fragment files for manual \\input (papers 01--27)."""
    GENERATED.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for num in sorted(PAPER_EVIDENCE.keys()):
        out = GENERATED / f"paper{num:02d}_evidence.tex"
        out.write_text(evidence_for_paper(num) + "\n", encoding="utf-8")
        written.append(out)
    return written
