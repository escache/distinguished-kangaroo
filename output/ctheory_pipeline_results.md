# Phase 1/2/3 pipeline results for #140 and #160

## Puzzle #140

- **Old fused R2 (flat / non-interval):** 46771.4
- **New fused R2 (weighted interval blend):** 47495.2
- **±5% R2 search window:** [45,121, 49,869] (4,749 values)

### Anchor targets from hunt_plan
- `gap5_predict`: R2=47,621  (R2(135)^2 / R2(130) from solved keys)
- `fused`: R2=47,495  (weighted blend of FUSED R2 predictors)
- `gap15`: R2=47,792  (R2(125)^2 / R2(110))
- `linreg`: R2=47,082  (log₂ R₂ ≈ 0.1115·N − 0.0871)

### Build anchor slots (post-#135 GPU slots)
- id=0 label=None r2=47,621 c1=2 c2=0 delta2=237472827 phase3_mode=d1
- id=1 label=None r2=47,495 c1=2 c2=0 delta2=236217834 phase3_mode=d1
- id=2 label=None r2=47,792 c1=2 c2=0 delta2=239181349 phase3_mode=d1

### Top 10 build_research_jobs (Phase 1/2 search jobs)
- prio=0 R2=32,003 C2=0 label=trailing
- prio=0 R2=47,621 C2=0 label=gap5_predict
- prio=1 R2=32,003 C2=1 label=trailing
- prio=1 R2=47,495 C2=0 label=fused
- prio=1 R2=47,621 C2=1 label=gap5_predict
- prio=2 R2=32,003 C2=2 label=trailing
- prio=2 R2=44,590 C2=0 label=pn_weighted
- prio=2 R2=47,495 C2=1 label=fused
- prio=2 R2=47,621 C2=2 label=gap5_predict
- prio=3 R2=44,590 C2=1 label=pn_weighted

## Puzzle #160

- **Old fused R2 (flat / non-interval):** 214471.7
- **New fused R2 (weighted interval blend):** 222838.1
- **±5% R2 search window:** [211,697, 233,979] (22,283 values)

### Anchor targets from hunt_plan
- `fused`: R2=222,838  (weighted blend of FUSED R2 predictors)
- `linreg`: R2=220,879  (log₂ R₂ ≈ 0.1115·N − 0.0871)

### Build anchor slots (post-#135 GPU slots)
- id=0 label=None r2=222,838 c1=2 c2=0 delta2=0 phase3_mode=d1
- id=1 label=None r2=220,879 c1=2 c2=0 delta2=0 phase3_mode=d1

### Top 10 build_research_jobs (Phase 1/2 search jobs)
- prio=0 R2=32,003 C2=0 label=trailing
- prio=1 R2=32,003 C2=1 label=trailing
- prio=1 R2=222,838 C2=0 label=fused
- prio=2 R2=32,003 C2=2 label=trailing
- prio=2 R2=208,063 C2=0 label=pn_weighted
- prio=2 R2=222,838 C2=1 label=fused
- prio=3 R2=208,063 C2=1 label=pn_weighted
- prio=3 R2=220,879 C2=0 label=linreg
- prio=3 R2=222,838 C2=2 label=fused
- prio=4 R2=208,063 C2=2 label=pn_weighted
