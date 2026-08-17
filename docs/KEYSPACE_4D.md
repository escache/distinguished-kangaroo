# 4D keyspace animation

`visualize_keyspace_4d.py` renders a standalone HTML animation of the derivation
relationships in the puzzle target database:

```
private key --[k*G]--> public key --[hash160]--> address
```

Every node lives in a shared 4-space; the fourth axis is the puzzle bit index
(keyspace depth), so rotating in the `xw`/`yw`/`zw` planes sweeps depth into
view and the anchor tower reads as a structure rather than a list.

```bash
python visualize_keyspace_4d.py                              # ring layout, all 160 targets
python visualize_keyspace_4d.py --layout raw --max-bits 80    # raw normalized coordinates
python visualize_keyspace_4d.py --json output/keyspace_4d.json
```

Output defaults to `output/keyspace_4d.html`; the file is regenerated on demand
and is not committed. Open it directly in a browser — there are no third-party scripts, styles, or fonts.

## Layouts

| layout | `x`, `y` | `z` | `w` |
| --- | --- | --- | --- |
| `ring` (default) | puzzle spoke angle × derivation shell (key < pubkey < address) | normalized value of the node (`k` position in range / point `x` / hash160) | keyspace depth |
| `raw` | normalized secp256k1 `(x, y)` for pubkeys, hash160 halves for addresses, `(range position, set-bit density)` for keys | same as above | keyspace depth |

`ring` is the legible one: each derivation chain is a radial segment. `raw`
shows the decorrelation directly — the pubkey point coordinates and the address
digest coordinates of the same puzzle are unrelated, which is also reported
numerically as `corr(pubkey.x, address hash160)` in the HUD.

## Controls

- per-plane angular-velocity sliders for all six 4D rotation planes
- 4D/3D viewer distance, zoom, motion-trail persistence, global speed
- depth window (bit range), node-kind and edge-kind filters, node labels
- drag = rotate `xw`/`yw`, shift+drag = rotate `xy`/`zw`, wheel = zoom, space = pause
- hover a node for its address, hash160, public key, or private key detail

## Library use

```python
from kangaroo_solver.keyspace_4d import build_scene, write_html, rotate4, project

scene = build_scene(max_bits=80, layout="ring")
write_html(scene, "output/keyspace_4d.html")
xy_scale = project(rotate4(scene.nodes[0].coords, {"xw": 0.4}))
```

`Scene4D.to_json()` emits the nodes/edges/stats payload that the template
inlines, for reuse in other renderers.
