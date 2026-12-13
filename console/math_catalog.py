"""Catalog of C-Theory identities, paper series, figures, and library docs."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PAPERS = REPO_ROOT / "papers"
DOCS = REPO_ROOT / "docs"
WIKI = REPO_ROOT / "wiki"
OUTPUT = REPO_ROOT / "output"

ROOTS = {
    "papers": PAPERS,
    "docs": DOCS,
    "wiki": WIKI,
    "output": OUTPUT,
}

ALLOWED_SUFFIXES = {
    ".md", ".tex", ".json", ".txt", ".pdf", ".png", ".svg", ".html", ".csv",
}

SERIES = [
    {"id": "01", "title": "C-Theory: five-level cubic hierarchy", "tier": "I",
     "tex": "ctheory_main.tex", "pdf": "ctheory_main.pdf", "group": "C-Theory core"},
    {"id": "01a", "title": "C-Theory arithmetic: theorems vs hunt cost", "tier": "I",
     "tex": "ctheory_arithmetic.tex", "pdf": "ctheory_arithmetic.pdf", "group": "C-Theory core"},
    {"id": "02", "title": "Deterministic anchor towers without key leakage", "tier": "I",
     "slug": "anchor_tower", "group": "C-Theory search"},
    {"id": "03", "title": "FUSED R₂ ensemble predictor", "tier": "II",
     "slug": "fused_r2", "group": "C-Theory search"},
    {"id": "04", "title": "Feasible R₂ lattices", "tier": "I",
     "slug": "feasible_r2_lattice", "group": "C-Theory search"},
    {"id": "05", "title": "Two-phase R₂ narrowing", "tier": "II",
     "slug": "two_phase_narrowing", "group": "C-Theory search"},
    {"id": "06", "title": "Calibrated D₁/R₁² ratio bands", "tier": "II",
     "slug": "d1_narrowing", "group": "C-Theory search"},
    {"id": "07", "title": "CLI fingerprints across 82 keys", "tier": "I",
     "slug": "cli_fingerprint", "group": "Evidence"},
    {"id": "08", "title": "Relation bundles for hunt campaigns", "tier": "I",
     "slug": "relation_bundle", "group": "Evidence"},
    {"id": "09", "title": "Bounded ECDLP certificates", "tier": "I",
     "slug": "bec", "group": "Evidence"},
    {"id": "10", "title": "ECDLP reduction window ranking", "tier": "II",
     "slug": "ecdlp_reduction", "group": "Evidence"},
    {"id": "11", "title": "Wrapped CT kangaroo: negative result", "tier": "III",
     "slug": "wrapped_ct_falsified", "group": "Falsification"},
    {"id": "12", "title": "Strategic Δ₂ hints", "tier": "II",
     "slug": "strategic_delta2", "group": "C-Theory search"},
    {"id": "13", "title": "Bit-flip hunt falsification", "tier": "III",
     "slug": "bit_flip_hunt", "group": "Falsification"},
    {"id": "14", "title": "Creator-method oracle", "tier": "III",
     "slug": "creator_oracle", "group": "Falsification"},
    {"id": "15", "title": "Falsification-driven hypothesis framework", "tier": "I",
     "slug": "hypothesis_framework", "group": "Methodology"},
    {"id": "16", "title": "Cubic primitive layers L0–L8", "tier": "I/II",
     "slug": "cubic_primitive_layers", "group": "Methodology"},
    {"id": "17", "title": "Unified keyspace framework", "tier": "II",
     "slug": "unified_keyspace", "group": "Methodology"},
    {"id": "18", "title": "Distinguished-point kangaroo pipeline", "tier": "I",
     "slug": "kangaroo_pipeline", "group": "Methodology"},
    {"id": "19", "title": "Self-improving classical Shor loop", "tier": "I",
     "slug": "shor_loop", "group": "Shor"},
    {"id": "20", "title": "Iterative-deepening BSGS (Rust)", "tier": "I",
     "slug": "bsgs_rust", "group": "Shor"},
    {"id": "21", "title": "Quantum vs classical resources for 256-bit ECDLP", "tier": "I",
     "slug": "quantum_resources", "group": "Shor"},
    {"id": "22", "title": "Node state variables (NSV)", "tier": "I",
     "slug": "nsv", "group": "AgentFlow"},
    {"id": "23", "title": "AgentFlow governance-first execution", "tier": "I",
     "slug": "agentflow_governance", "group": "AgentFlow"},
    {"id": "24", "title": "Executable graph specifications", "tier": "I",
     "slug": "graph_spec", "group": "AgentFlow"},
    {"id": "25", "title": "Life-framework maps to agent programs", "tier": "I",
     "slug": "life_map", "group": "AgentFlow"},
    {"id": "26", "title": "The .af language", "tier": "I",
     "slug": "af_language", "group": "AgentFlow"},
    {"id": "27", "title": "Umbrella report: C-Theory + ECDLP + governance", "tier": "I/II/III",
     "slug": "umbrella", "group": "Umbrella"},
]

LIBRARY = [
    {"title": "C-Theory cheat sheet", "root": "papers", "path": "CTHEORY_CHEATSHEET.md", "group": "Math"},
    {"title": "Arithmetic theorems (machine-checked)", "root": "papers", "path": "snapshots/ctheory_arithmetic.md", "group": "Math"},
    {"title": "C-Theory architecture diagram", "root": "docs", "path": "ctheory-diagram.md", "group": "Math"},
    {"title": "Complete architecture (L0–L8 hunt stack)", "root": "docs", "path": "ctheory-complete-architecture.md", "group": "Math"},
    {"title": "Cubic primitive layers", "root": "papers", "path": "cubic_primitive_layers.md", "group": "Math"},
    {"title": "Post-slot scaling analysis", "root": "docs", "path": "scaling-analysis.md", "group": "Math"},
    {"title": "BIP32 / chain-code / GLV", "root": "papers", "path": "bip32_mask_chaincode_glv.md", "group": "Math"},
    {"title": "4D keyspace relationships", "root": "docs", "path": "KEYSPACE_4D.md", "group": "Math"},
    {"title": "Full technical manuscript", "root": "papers", "path": "bitcoin_research_manuscript.md", "group": "Reports"},
    {"title": "Honest puzzle status note", "root": "output", "path": "PUZZLE_STATUS_NOTE.md", "group": "Reports"},
    {"title": "C-Theory backtest snapshot", "root": "papers", "path": "snapshots/ctheory_backtest.md", "group": "Reports"},
    {"title": "Search narrowing ladder", "root": "papers", "path": "snapshots/search_narrowing_ladder.md", "group": "Reports"},
    {"title": "Deeper decomposition limits", "root": "papers", "path": "snapshots/deeper_decomposition_backtest.md", "group": "Reports"},
    {"title": "Glossary", "root": "wiki", "path": "Glossary.md", "group": "Orientation"},
    {"title": "Evidence and claims", "root": "wiki", "path": "Evidence-and-Claims.md", "group": "Orientation"},
]

FIGURES = [
    {"file": "fig_ctheory_tower_p135.png", "caption": "C-Theory tower at #135 — R/S chain vs remainder bit widths"},
    {"file": "fig_undecomposed_fill.png", "caption": "Undecomposed remainder fill ratios across solved keys"},
    {"file": "fig1_r2_growth.png", "caption": "R₂ growth vs puzzle number N"},
    {"file": "fig_law45_log2_r2.png", "caption": "Law: log₂(R₂) ≈ (N−1)/9"},
    {"file": "fig2_loo_histogram.png", "caption": "Leave-one-out FUSED R₂ error histogram"},
    {"file": "fig4_expected_work.png", "caption": "Expected work: tower slots vs plain kangaroo"},
    {"file": "fig5_gpu_cost.png", "caption": "GPU cost model for D₁ slot hunts"},
    {"file": "fig_bip32_mask_chaincode_glv.svg", "caption": "BIP32 mask, chain-code, and GLV endomorphism"},
]

IDENTITIES = [
    {
        "id": "tower",
        "title": "Cubic tower (Tier I, lossless re-encoding)",
        "tex": [
            "k  = R₁³ + C₁·R₁² + D₁",
            "R₁ = R₂³ + C₂·R₂² + Δ₂",
            "R₂ = S₃³ + γ₃·S₃² + δ₃",
            "S₃ = S₄³ + γ₄·S₄² + δ₄",
            "S₄ = S₅³ + γ₅·S₅² + δ₅",
        ],
        "note": "Same template at every level: X = R³ + C·R² + rem, rem ∈ [0, R²). Round-trips on the solved corpus. A bijection cannot reduce ECDLP entropy by itself.",
    },
    {
        "id": "anchors",
        "title": "Anchor tower (deterministic from N only)",
        "tex": ["S_L = ⌊2^((N−1) / 3^L)⌋    L = 3…8"],
        "note": "Exact on the corpus for L=4…8; one S₃ miss at N=63. No key material is used.",
    },
    {
        "id": "collision",
        "title": "Pollard kangaroo collision",
        "tex": ["d = k_tame + dist_tame − dist_wild  (mod n)", "same x, opposite herds"],
        "note": "Needs a pubkey. Address-only targets (#71) cannot run kangaroo.",
    },
    {
        "id": "phase3",
        "title": "Phase-3 D₁ kangaroo target",
        "tex": ["Q = P − (R₁³ + C₁·R₁²)·G", "D₁·G = Q,  D₁ ∈ [0, R₁²)"],
        "note": "Each (R₁, C₁) slot is an independent bounded ECDLP. Headline wrapped-CT speedup is retracted.",
    },
    {
        "id": "budget",
        "title": "Slot budget vs plain kangaroo",
        "tex": [
            "plain kangaroo ≈ 2 · √(interval)   (~2^{N/2})",
            "tower cost ≥ √m × single-slot kangaroo",
            "break-even needs a true prior on R₁ (≈22 bits at N=135)",
        ],
        "note": "FUSED ±3% does not supply that prior. Honest expected work of the 96-slot fanout is worse than interval kangaroo.",
    },
]


def _file_record(root: Path, rel: str) -> dict | None:
    path = (root / rel).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return None
    if not path.is_file():
        return {"path": rel, "exists": False, "size": 0}
    size = path.stat().st_size
    return {"path": rel, "exists": size > 0, "size": size}


def series_records() -> list[dict]:
    records = []
    for paper in SERIES:
        item = dict(paper)
        if paper["id"] in {"01", "01a"}:
            tex = _file_record(PAPERS, paper["tex"])
            pdf = _file_record(PAPERS, paper["pdf"])
        else:
            slug = paper["slug"]
            num = paper["id"]
            tex = _file_record(PAPERS, f"series/paper{num}_{slug}.tex")
            pdf = _file_record(PAPERS, f"series/paper{num}_{slug}.pdf")
            item["tex"] = f"series/paper{num}_{slug}.tex"
            item["pdf"] = f"series/paper{num}_{slug}.pdf"
        item["tex_file"] = tex
        item["pdf_file"] = pdf
        records.append(item)
    return records


def figure_records() -> list[dict]:
    records = []
    for fig in FIGURES:
        rec = dict(fig)
        rec.update(_file_record(PAPERS / "figures", fig["file"]) or {})
        rec["url"] = f"/api/math/file?root=papers&path=figures/{fig['file']}"
        records.append(rec)
    return records


def library_records() -> list[dict]:
    records = []
    for doc in LIBRARY:
        rec = dict(doc)
        rec.update(_file_record(ROOTS[doc["root"]], doc["path"]) or {})
        records.append(rec)
    return records


def catalog() -> dict:
    return {
        "identities": IDENTITIES,
        "series": series_records(),
        "library": library_records(),
        "figures": figure_records(),
        "shor_pdf": _file_record(PAPERS, "main.pdf"),
    }
