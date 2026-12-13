# Prediction from puzzle index N: current status

The puzzle index determines the allowed key range `[2^(N-1), 2^N-1]`. It also determines several high-level cubic anchors and coefficients over some entire ranges; see `coefficient_interval_audit_20261019.md`. Those fixed values do not locate the private key inside its range.

To test whether N predicts that location, define the normalized offset `q_N = (k_N - 2^(N-1)) / 2^(N-1)`. Four prespecified index-only rules were considered: constant mean, linear in N, quadratic in N, and reciprocal in N. Training-only leave-one-out squared error selected the rule on solved tiers 67–100. It was then evaluated once on solved tiers 105, 110, 115, 120, 125, 130, and 135. For 3,000 controls, a random key was sampled within each original tier and the entire selection and evaluation repeated.

The selected rule was the training mean, `q ≈ 0.4112`. Its held-out mean absolute error was **0.1848** of a puzzle interval, versus **0.1403** for the uninformed midpoint `q=0.5`. Only two of seven held-out keys landed within ±0.05 interval widths of the prediction; 12% of controls achieved at least two such hits. The model's gain over midpoint was -0.0445; 64.7% of controls achieved at least that gain. There is **no validated index-to-offset prediction** from these tested rules.

This test does not exclude every nonlinear or generator-based relation. The seven held-out keys are a small sample, and they have now been examined; fitting a new curve to them would not constitute a fresh holdout result. A proposed generator should specify its state, output encoding, and index schedule independently, then make exact predictions for newly solved or otherwise withheld high-index keys.

Reproduce from repository root: `python3 -m research.analysis.index_offset_holdout_20261019`. Per-tier actual values and predictions are in `index_offset_holdout_20261019.json`. Input CSV SHA-256 `d8f84ac0c35bc4f10b163ed9ee6b21538a393d943e734fdca8726d846b23b7c4`; script SHA-256 `fe79f18dc5f2eb46b25dacd33a3f1e016a0b8d4e71ce4d2155b10d12bdf337ce`; output JSON SHA-256 `1399703a793832d64093d6e5793c26c50ebae94fa3c8ed4a3008c17361fc0962`.
