#!/usr/bin/env python3
"""
Generate puzzle #140 PDF fact sheet (confidence, costs, backtest, process).

  python3 scripts/generate_puzzle140_factsheet.py
  python3 scripts/generate_puzzle140_factsheet.py --html-only
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.ctheory import d1_kangaroo_required_ops, kangaroo_ops  # noqa: E402
from kangaroo_solver.gpu_cost import (  # noqa: E402
    GPU_PROFILE_SOURCE,
    GPU_THROUGHPUT_PROFILES,
    PLAYBOOK_COMPLETION_FACTOR,
    estimate_batch,
)
from kangaroo_solver.hunt_plan import calibration_summary  # noqa: E402
from kangaroo_solver.research import two_phase_narrow_r2  # noqa: E402
from kangaroo_solver.wrapped_export import (  # noqa: E402
    build_anchor_slots,
    build_minimal_slots,
    build_narrow_slots,
)

PUZZLE = 140
OUT_HTML = REPO / "output" / "puzzle140_factsheet.html"
OUT_PDF = REPO / "output" / "puzzle140_factsheet.pdf"

# Vultr 8× A100 SXM bare metal (catalog snapshot in gpu_cost.py)
VULTR_8XA100_HR = 20.62


def _cost_row(label: str, slots: list[dict], gpus: int) -> dict:
    r1s = [s["r1"] for s in slots]
    est = estimate_batch(r1s, num_gpus=gpus, completion_factor=PLAYBOOK_COMPLETION_FACTOR)
    wall_h = est["wall_hours"]
    return {
        "tier": label,
        "slots": len(slots),
        "ops_bits": est["ops_bits_per_slot"],
        "wall_hours": wall_h,
        "wall_days": est["wall_days"],
        "cost_usd": round(wall_h * VULTR_8XA100_HR, 0),
    }


def _ops_bits(r1: int) -> float:
    return round(math.log2(d1_kangaroo_required_ops(r1)), 2)


def render_html(cal: dict, costs: list[dict], *, gpus: int = 8) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    minimal = build_minimal_slots(PUZZLE, fused_first=True)[0]
    anchors = build_anchor_slots(PUZZLE)
    classical_bits = cal["classical_ops_bits"]
    min_ops = _ops_bits(minimal["r1"])
    speedup = classical_bits - min_ops

    anchor_rows = "".join(
        f"<tr><td>{s['r2_label']}</td><td>{s['r2']:,}</td>"
        f"<td>{s['delta2']:,}</td><td>2^{_ops_bits(s['r1'])}</td></tr>"
        for s in anchors
    )
    cost_rows = "".join(
        f"<tr><td>{c['tier']}</td><td>{c['slots']}</td>"
        f"<td>2^{c['ops_bits']}</td><td>{c['wall_days']:.1f} d</td>"
        f"<td>${c['cost_usd']:,.0f}</td></tr>"
        for c in costs
    )

    k135_line = (
        "Loaded — gap5 model active for R₂ prediction."
        if cal["puzzle135_key_loaded"]
        else "<strong>Not in database.</strong> Add k135 to <code>data/puzzle_targets.csv</code> "
        "to unlock gap5 anchor (highest-confidence post-solve signal)."
    )
    gap5_display = f"{cal['gap5_seq']:,}" if cal["gap5_seq"] else "pending k135 ingest"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Puzzle #140 — C-Theory Fact Sheet</title>
<style>
  @page {{ size: letter; margin: 0.55in; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", Helvetica, Arial, sans-serif;
    font-size: 9.5pt;
    line-height: 1.35;
    color: #1a1a1a;
    max-width: 7.5in;
    margin: 0 auto;
    padding: 0.2in;
  }}
  h1 {{ font-size: 18pt; margin: 0 0 4px; color: #0d1b2a; }}
  h2 {{
    font-size: 11pt; margin: 14px 0 6px; padding-bottom: 3px;
    border-bottom: 2px solid #1b4965; color: #1b4965;
    page-break-after: avoid;
  }}
  h3 {{ font-size: 10pt; margin: 10px 0 4px; color: #415a77; }}
  .meta {{ font-size: 8.5pt; color: #555; margin-bottom: 12px; }}
  .badge {{
    display: inline-block; padding: 2px 8px; border-radius: 4px;
    font-size: 8pt; font-weight: 600; margin-right: 6px;
  }}
  .tier1 {{ background: #d8f3dc; color: #1b4332; }}
  .tier2 {{ background: #fff3cd; color: #664d03; }}
  .tier3 {{ background: #f8d7da; color: #842029; }}
  table {{
    width: 100%; border-collapse: collapse; font-size: 8.5pt; margin: 6px 0 10px;
  }}
  th, td {{ border: 1px solid #ccc; padding: 4px 6px; text-align: left; }}
  th {{ background: #e9ecef; font-weight: 600; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .summary-box {{
    background: #f0f4f8; border-left: 4px solid #1b4965;
    padding: 8px 10px; margin: 8px 0;
  }}
  .warn {{ background: #fff8e6; border-left: 4px solid #e9a100; padding: 6px 10px; margin: 8px 0; }}
  ol.steps {{ margin: 4px 0; padding-left: 18px; }}
  ol.steps li {{ margin-bottom: 3px; }}
  code {{ font-size: 8pt; background: #f1f3f5; padding: 1px 3px; }}
  .footer {{ font-size: 7.5pt; color: #777; margin-top: 16px; border-top: 1px solid #ddd; padding-top: 6px; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  @media print {{
    body {{ padding: 0; }}
    h2 {{ page-break-after: avoid; }}
    table, .summary-box {{ page-break-inside: avoid; }}
  }}
</style>
</head>
<body>

<h1>Bitcoin Puzzle #140 — C-Theory Fact Sheet</h1>
<p class="meta">Generated {ts} · distinguished-kangaroo · Post-#135 solve hunt</p>

<div class="summary-box">
  <strong>Target:</strong> {cal['address']} · <strong>14.0 BTC</strong> · pubkey known<br/>
  <strong>Classical kangaroo:</strong> ~2^{classical_bits} ops (not viable) ·
  <strong>C-Theory D1:</strong> ~2^{min_ops} ops/slot (~2^{speedup:.0f}× faster)<br/>
  <strong>Recommended path:</strong> GPU D1 kangaroo · anchor tier (3 slots) → narrow (96) → lattice
</div>

<h2>1. Confidence framework</h2>
<div class="two-col">
  <div>
    <span class="badge tier1">Tier I — Proven</span>
    <ul style="margin:4px 0;padding-left:16px;font-size:8.5pt;">
      <li>Cubic identity exact on <strong>82/82</strong> solved keys (N=1..130)</li>
      <li>S₃ anchor: <strong>81/82</strong> exact; S₄..S₈ <strong>82/82</strong></li>
      <li>C₁,C₂ ∈ {{0,1,2}} for N≥67: <strong>100%</strong></li>
      <li>D1 kangaroo √-law: ops ≈ 2^(W/2 + 1.06)</li>
    </ul>
  </div>
  <div>
    <span class="badge tier2">Tier II — Heuristic</span>
    <ul style="margin:4px 0;padding-left:16px;font-size:8.5pt;">
      <li>FUSED R₂ LOO ±3%: <strong>67.4%</strong> (43 puzzles)</li>
      <li>FUSED R₂ LOO ±5%: <strong>83.7%</strong></li>
      <li>Blind full-slot recovery: <strong>31.2%</strong> (focus tier)</li>
      <li>Δ₂ in top-16 if R₂ correct: <strong>100%</strong> (N≥105)</li>
    </ul>
  </div>
</div>
<span class="badge tier3">Tier III — Falsified</span>
<span style="font-size:8.5pt;">Wrapped CT N≥105 · TRAILING_138=k135 · LOW71±24b · blind D₁/R₁² ratios · CPU-only D1 hunt</span>

<h2>2. Puzzle #140 parameters</h2>
<table>
  <tr><th>Parameter</th><th>Value</th><th>Notes</th></tr>
  <tr><td>Pubkey</td><td style="font-size:7pt;word-break:break-all;">{cal['pubkey']}</td><td>Kangaroo-eligible</td></tr>
  <tr><td>Range</td><td>2<sup>139</sup> .. 2<sup>140</sup>−1</td><td>140-bit key</td></tr>
  <tr><td>S₃ / S₄ anchors</td><td>{cal['s3']} / {cal['s4']}</td><td>Deterministic (Tier I)</td></tr>
  <tr><td>FUSED R₂</td><td class="num">{cal['fused_r2']:,.1f}</td><td>Primary prediction</td></tr>
  <tr><td>gap5 R₂ (#140)</td><td class="num">{gap5_display}</td><td>R₂(135)²/R₂(130)</td></tr>
  <tr><td>gap15 R₂</td><td class="num">{cal['gap15_r2']:,.0f}</td><td>Secondary model</td></tr>
  <tr><td>linreg R₂</td><td class="num">{cal['linreg_r2']:,.1f}</td><td>log₂R₂ ≈ 0.1115·N − 0.0871</td></tr>
  <tr><td>R₂ lattice</td><td class="num">{cal['lattice_count']:,}</td><td>{cal['lattice_min']:,}..{cal['lattice_max']:,}</td></tr>
  <tr><td>two_phase pool</td><td class="num">{len(two_phase_narrow_r2(PUZZLE)):,}</td><td>51% R₂ cut from lattice</td></tr>
  <tr><td>R₂ window @ N≥140</td><td class="num">±{cal['default_r2_pct_focus']*100:.0f}%</td><td>Manuscript minimum</td></tr>
</table>

<div class="warn">
  <strong>#135 calibration:</strong> {k135_line}
</div>

<h2>3. Historical backtest data</h2>
<h3>Leave-one-out FUSED R₂ (N=40..130, n=43)</h3>
<table>
  <tr><th>Window</th><th class="num">Hit rate</th><th class="num">N≥105 only</th></tr>
  <tr><td>±1% (quick)</td><td class="num">53.5%</td><td class="num">50.0%</td></tr>
  <tr><td>±3% (normal)</td><td class="num">67.4%</td><td class="num">83.3%</td></tr>
  <tr><td>±5% (wide)</td><td class="num">83.7%</td><td class="num">100.0%</td></tr>
  <tr><td>focus anchors</td><td class="num">20.9%</td><td class="num">—</td></tr>
</table>
<p style="font-size:8pt;margin:4px 0;">Mean |R₂ error|: 2.56% · Max: 9.79% (N=40) · Fitted log₂R₂ = 0.1122·N − 0.1408</p>

<h3>Blind hunt pipeline (before GPU work)</h3>
<table>
  <tr><th>Stage</th><th class="num">Hit rate</th></tr>
  <tr><td>R₂ in search window</td><td class="num">68.8%</td></tr>
  <tr><td>Δ₂ in top-16 hints</td><td class="num">37.5%</td></tr>
  <tr><td>C₁ ordering</td><td class="num">100%</td></tr>
  <tr><td><strong>Full slot (R₂+Δ₂+C₁)</strong></td><td class="num"><strong>31.2%</strong></td></tr>
</table>
<p style="font-size:8pt;">High-N (N≥105) full-slot hits in backtest: #105, #115, #120, #125, #130. Miss: #110 (R₂ out of window).</p>

<h2>4. Cost &amp; time estimates ({gpus}× GPU)</h2>
<p style="font-size:8pt;margin:2px 0;">
  Throughput: <strong>{GPU_THROUGHPUT_PROFILES['RTX 4090']/1e9:.0f} GKeys/s/GPU</strong> ({GPU_PROFILE_SOURCE})<br/>
  Completion factor: <strong>{PLAYBOOK_COMPLETION_FACTOR}×</strong> over √-law expected ops ·
  Vultr 8×A100: <strong>${VULTR_8XA100_HR:.2f}/hr</strong> (benchmark hardware may differ)
</p>
<table>
  <tr><th>Tier</th><th class="num">Slots</th><th class="num">Ops/slot</th><th class="num">Wall ({gpus} GPU)</th><th class="num">Est. cost</th></tr>
  {cost_rows}
  <tr style="background:#fff3cd;"><td>Classical (do not run)</td><td class="num">1</td>
      <td class="num">2^{classical_bits}</td><td class="num">~860 yr</td><td class="num">—</td></tr>
</table>

<h2>5. Anchor slots (first GPU bet)</h2>
<table>
  <tr><th>Model</th><th class="num">R₂</th><th class="num">Δ₂</th><th class="num">D1 ops</th></tr>
  {anchor_rows}
</table>

<h2>6. Hunt process</h2>
<ol class="steps">
  <li><strong>Ingest k135</strong> → <code>data/puzzle_targets.csv</code> → re-run calibration</li>
  <li><strong>Benchmark</strong> one GPU (measure actual GKeys/s on your hardware)</li>
  <li><strong>Export anchor</strong> → <code>python3 scripts/setup_puzzle140.py --export anchor --gpus {gpus}</code></li>
  <li><strong>GPU hunt</strong> → <code>PUZZLE=140 bash vultr/run_puzzle140_hunt.sh</code></li>
  <li><strong>On miss → narrow 96</strong> → <code>export_ctheory_gpu_d1.py --puzzle 140 --tier narrow --d1-preset two_phase_high_n</code></li>
  <li><strong>On miss → D1 phase 2 tails</strong> → same with <code>--d1-phase 2</code></li>
  <li><strong>On miss → lattice top-200</strong> → <code>--tier lattice --max-slots 200</code></li>
  <li><strong>On hit</strong> → <code>recover_k_from_d1.py --puzzle 140 --manifest …/manifest.json</code></li>
</ol>

<h2>7. Current research status</h2>
<table>
  <tr><th>Item</th><th>Status</th></tr>
  <tr><td>Puzzle #135</td><td><strong>Solved</strong> (user-confirmed; ingest key for gap5)</td></tr>
  <tr><td>Puzzle #140</td><td>Unsolved · C-Theory hunt tooling ready</td></tr>
  <tr><td>Phase 3 mode</td><td>d1_kangaroo (Wrapped CT falsified at N≥105)</td></tr>
  <tr><td>D1 narrowing</td><td>two_phase_high_n: 6/6 union on #105–#130 calibration set</td></tr>
  <tr><td>R₂ narrowing</td><td>two_phase: 2,429→1,195 at #135; 3,571→1,522 at #140</td></tr>
  <tr><td>TRAILING metadata</td><td>Not applicable to #140 range</td></tr>
  <tr><td>GLV 2D kangaroo</td><td>Documented, not implemented</td></tr>
</table>

<h2>8. Key commands</h2>
<pre style="font-size:7.5pt;background:#f8f9fa;padding:8px;overflow-x:auto;">
python3 scripts/setup_puzzle140.py
python3 scripts/generate_puzzle140_factsheet.py
python3 scripts/setup_puzzle140.py --export anchor --gpus {gpus}
PUZZLE=140 bash vultr/run_puzzle140_hunt.sh
python3 export_ctheory_gpu_d1.py --puzzle 140 --tier narrow --d1-preset two_phase_high_n --gpus {gpus}
</pre>

<div class="footer">
  Sources: output/ctheory_backtest.md · output/ctheory_confidence_report.md ·
  output/ctheory_hunt_backtest.md · papers/bitcoin_research_manuscript.md ·
  kangaroo_solver/gpu_cost.py · output/puzzle140_calibration.json
</div>
</body>
</html>"""


def html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    """Optional Chrome headless render (may hang in some environments)."""
    chrome = Path("/usr/local/bin/google-chrome")
    if not chrome.is_file():
        raise FileNotFoundError("google-chrome not found")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(chrome),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        f"file://{html_path.resolve()}",
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=30)


def render_pdf_fpdf(cal: dict, costs: list[dict], *, gpus: int, out: Path) -> None:
    from fpdf import FPDF

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    minimal = build_minimal_slots(PUZZLE, fused_first=True)[0]
    classical_bits = cal["classical_ops_bits"]
    min_ops = _ops_bits(minimal["r1"])
    anchors = build_anchor_slots(PUZZLE)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, "Bitcoin Puzzle #140 - C-Theory Fact Sheet", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 5, f"Generated {ts} | distinguished-kangaroo | Post-#135 solve hunt", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "Executive summary", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    w = pdf.epw
    for line in [
        f"Target: {cal['address']} | 14.0 BTC | pubkey known",
        f"Classical kangaroo: ~2^{classical_bits} ops (NOT viable)",
        f"C-Theory D1: ~2^{min_ops} ops/slot (~2^{classical_bits - min_ops:.0f}x faster)",
        "Path: GPU D1 kangaroo -> anchor (3 slots) -> narrow (96) -> lattice",
    ]:
        pdf.multi_cell(w, 4.5, line)
    pdf.ln(1)

    def section(title: str) -> None:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(27, 73, 101)
        pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "", 8.5)

    def table(headers: list[str], rows: list[list[str]], widths: list[int]) -> None:
        pdf.set_font("Helvetica", "B", 8)
        for h, w in zip(headers, widths):
            pdf.cell(w, 5, h, border=1)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for row in rows:
            for cell, w in zip(row, widths):
                pdf.cell(w, 5, str(cell)[:42], border=1)
            pdf.ln()

    section("1. Confidence framework")
    table(
        ["Tier", "Evidence", "Rate / status"],
        [
            ["I Proven", "Cubic identity on solved keys", "82/82 exact"],
            ["I Proven", "S3 = floor(2^((N-1)/27))", "81/82 exact"],
            ["I Proven", "C1,C2 in {0,1,2} for N>=67", "100%"],
            ["II Heuristic", "FUSED R2 in +/-3% window (LOO)", "67.4%"],
            ["II Heuristic", "FUSED R2 in +/-5% window (LOO)", "83.7%"],
            ["II Heuristic", "Full slot blind recovery", "31.2%"],
            ["II Heuristic", "Delta2 in top-16 if R2 correct", "100% (N>=105)"],
            ["III Falsified", "Wrapped CT, TRAILING=k135, LOW71", "Do not use"],
        ],
        [22, 88, 80],
    )
    pdf.ln(2)

    section("2. Puzzle #140 parameters")
    gap5 = f"{cal['gap5_seq']:,}" if cal["gap5_seq"] else "pending k135 ingest"
    k135 = "loaded" if cal["puzzle135_key_loaded"] else "MISSING - add to puzzle_targets.csv"
    table(
        ["Parameter", "Value"],
        [
            ["FUSED R2", f"{cal['fused_r2']:,.1f}"],
            ["gap5 R2", gap5],
            ["gap15 R2", f"{cal['gap15_r2']:,.0f}"],
            ["linreg R2", f"{cal['linreg_r2']:,.1f}"],
            ["S3 / S4", f"{cal['s3']} / {cal['s4']}"],
            ["R2 lattice", f"{cal['lattice_count']:,} ({cal['lattice_min']:,}..{cal['lattice_max']:,})"],
            ["two_phase pool", f"{len(two_phase_narrow_r2(PUZZLE)):,}"],
            ["R2 window N>=140", f"+/-{cal['default_r2_pct_focus']*100:.0f}%"],
            ["#135 key in DB", k135],
        ],
        [45, 145],
    )
    pdf.ln(2)

    section("3. Historical backtest (leave-one-out)")
    table(
        ["Window", "Hit rate", "N>=105"],
        [
            ["+/-1% quick", "53.5%", "50.0%"],
            ["+/-3% normal", "67.4%", "83.3%"],
            ["+/-5% wide", "83.7%", "100.0%"],
            ["focus anchors", "20.9%", "-"],
        ],
        [40, 40, 40],
    )
    pdf.set_font("Helvetica", "", 8)
    pdf.multi_cell(w, 4, "Blind pipeline: R2 window 68.8% | Delta2 hints 37.5% | C1 order 100% | Full slot 31.2%")
    pdf.multi_cell(w, 4, "Mean |R2 error| 2.56% | log2(R2) = 0.1122*N - 0.1408")
    pdf.ln(2)

    section(f"4. Cost estimates ({gpus}x GPU, 2.5x completion factor)")
    pdf.set_font("Helvetica", "", 7.5)
    pdf.multi_cell(w, 4, f"Throughput: {GPU_THROUGHPUT_PROFILES['RTX 4090']/1e9:.0f} GKeys/s/GPU (RTX 4090 benchmark). Vultr 8xA100: ${VULTR_8XA100_HR}/hr.")
    table(
        ["Tier", "Slots", "Ops/slot", "Wall", "Cost"],
        [
            [c["tier"], str(c["slots"]), f"2^{c['ops_bits']}", f"{c['wall_days']:.1f}d", f"${c['cost_usd']:,.0f}"]
            for c in costs
        ] + [["Classical (skip)", "1", f"2^{classical_bits}", "~860 yr", "-"]],
        [52, 14, 22, 22, 24],
    )
    pdf.ln(2)

    section("5. Anchor slots (first GPU bet)")
    table(
        ["Model", "R2", "Delta2", "D1 ops"],
        [
            [s["r2_label"], f"{s['r2']:,}", f"{s['delta2']:,}", f"2^{_ops_bits(s['r1'])}"]
            for s in anchors
        ],
        [28, 28, 32, 28],
    )
    pdf.ln(2)

    section("6. Hunt process")
    steps = [
        "1. Ingest k135 into data/puzzle_targets.csv",
        "2. Benchmark one GPU (measure GKeys/s)",
        "3. Export anchor: python3 scripts/setup_puzzle140.py --export anchor --gpus 8",
        "4. Hunt: PUZZLE=140 bash vultr/run_puzzle140_hunt.sh",
        "5. Miss -> narrow 96: export_ctheory_gpu_d1.py --puzzle 140 --tier narrow",
        "6. Miss -> D1 phase 2 tails (--d1-phase 2)",
        "7. Miss -> lattice top-200",
        "8. Hit -> recover_k_from_d1.py --puzzle 140 --manifest .../manifest.json",
    ]
    for s in steps:
        pdf.multi_cell(w, 4.5, s)

    pdf.ln(2)
    section("7. Current research status")
    table(
        ["Item", "Status"],
        [
            ["#135", "Solved (ingest key for gap5)"],
            ["#140", "Unsolved - hunt tooling ready"],
            ["Phase 3", "d1_kangaroo (Wrapped CT falsified)"],
            ["D1 preset", "two_phase_high_n (6/6 on #105-130)"],
            ["TRAILING", "Not applicable to #140"],
            ["GLV 2D kangaroo", "Not implemented"],
        ],
        [50, 140],
    )

    pdf.ln(3)
    pdf.set_font("Helvetica", "I", 7)
    pdf.multi_cell(
        w, 3.5,
        "Sources: ctheory_backtest.md, ctheory_confidence_report.md, ctheory_hunt_backtest.md, "
        "bitcoin_research_manuscript.md, puzzle140_calibration.json",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gpus", type=int, default=8)
    ap.add_argument("--html-only", action="store_true")
    ap.add_argument("-o", type=Path, default=OUT_PDF)
    args = ap.parse_args()

    cal = calibration_summary(PUZZLE)
    costs = [
        _cost_row("minimal (FUSED #1)", [build_minimal_slots(PUZZLE)[0]], args.gpus),
        _cost_row("anchor (3 models)", build_anchor_slots(PUZZLE), args.gpus),
        _cost_row("narrow (96 slots)", build_narrow_slots(PUZZLE, max_slots=96), args.gpus),
    ]

    html = render_html(cal, costs, gpus=args.gpus)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html)
    print(f"Wrote {OUT_HTML}")

    if not args.html_only:
        pdf_path = args.o
        render_pdf_fpdf(cal, costs, gpus=args.gpus, out=pdf_path)
        print(f"Wrote {pdf_path} ({pdf_path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
