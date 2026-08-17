"""Tests for the 4D keyspace embedding and its standalone animation renderer."""

from __future__ import annotations

import json
import math

import pytest

from kangaroo_solver.keyspace_4d import (
    LAYOUTS,
    ROTATION_PLANES,
    build_scene,
    hash160_of_pubkey,
    pearson,
    project,
    render_html,
    rotate4,
    spoke_angle,
    unit,
    uniformity,
    write_html,
)
from kangaroo_solver.puzzle_db import load_puzzles


def test_unit_maps_onto_symmetric_interval():
    assert unit(0, 16) == pytest.approx(-1.0)
    assert unit(8, 16) == pytest.approx(0.0)
    assert unit(15, 16) == pytest.approx(0.875)
    with pytest.raises(ValueError):
        unit(1, 0)


def test_hash160_matches_puzzle_db():
    puzzles = [p for p in load_puzzles() if p.has_pubkey][:12]
    assert puzzles
    for puzzle in puzzles:
        assert hash160_of_pubkey(puzzle.public_key) == puzzle.hash160


@pytest.mark.parametrize("layout", LAYOUTS)
def test_scene_nodes_stay_inside_unit_hypercube(layout):
    scene = build_scene(max_bits=40, layout=layout)
    assert scene.nodes
    for node in scene.nodes:
        for value in node.coords:
            assert -1.0001 <= value <= 1.0001, (node.id, node.coords)


def test_scene_edges_reference_known_nodes_and_relations():
    scene = build_scene(max_bits=30)
    ids = {n.id for n in scene.nodes}
    kinds = {e.kind for e in scene.edges}
    assert kinds == {"scalar-mul", "hash160", "tower"}
    for edge in scene.edges:
        assert edge.source in ids and edge.target in ids
    # every puzzle with a known pubkey gets the full key -> pubkey -> address chain
    hashed = {e.source for e in scene.edges if e.kind == "hash160"}
    assert hashed == {n.id for n in scene.nodes if n.kind == "pubkey"}


def test_ring_angle_is_index_driven_and_digest_angle_is_not():
    puzzles = [p for p in load_puzzles() if p.number <= 20]
    ring = [spoke_angle(p, 20, "ring") for p in puzzles]
    digest = [spoke_angle(p, 20, "digest") for p in puzzles]
    # ring couples the angle to the bit index (the helix is a layout artifact)
    assert ring == sorted(ring)
    assert all(0.0 <= a < 2 * math.pi for a in ring + digest)
    # digest angles come from hash160 instead, so they are not index-ordered
    assert digest != sorted(digest)


def test_uniformity_reports_ks_per_sample():
    stats = uniformity([p for p in load_puzzles() if p.number <= 60])
    for name in ("key_position", "pubkey_x", "hash160"):
        assert 0.0 <= stats[f"ks_{name}_d"] <= 1.0
        assert 0.0 <= stats[f"ks_{name}_p"] <= 1.0
        assert stats[f"ks_{name}_n"] > 0
    assert uniformity([])["ks_hash160_n"] == 0.0


def test_solved_puzzles_contribute_key_nodes():
    with_keys = build_scene(max_bits=30, include_keys=True)
    without_keys = build_scene(max_bits=30, include_keys=False)
    assert any(n.kind == "key" for n in with_keys.nodes)
    assert not any(n.kind == "key" for n in without_keys.nodes)
    assert len(with_keys.nodes) > len(without_keys.nodes)


def test_build_scene_rejects_bad_layout_and_empty_selection():
    with pytest.raises(ValueError):
        build_scene(layout="hypercube")
    with pytest.raises(ValueError):
        build_scene(puzzles=[])


def test_rotate4_preserves_norm():
    point = (0.3, -0.7, 0.5, 0.9)
    angles = {plane: 0.3 + 0.1 * i for i, plane in enumerate(ROTATION_PLANES)}
    rotated = rotate4(point, angles)
    assert math.fsum(v * v for v in rotated) == pytest.approx(math.fsum(v * v for v in point))
    assert rotate4(point, {}) == point


def test_projection_scale_grows_toward_viewer():
    near = project((0.2, 0.2, 0.5, 0.8))
    far = project((0.2, 0.2, 0.5, -0.8))
    assert near[2] > far[2]
    assert abs(near[0]) > abs(far[0])
    with pytest.raises(ValueError):
        project((0, 0, 0, 0), w_distance=0.5)


def test_pearson_bounds():
    assert pearson([1, 2, 3], [2, 4, 6]) == pytest.approx(1.0)
    assert pearson([1, 2, 3], [6, 4, 2]) == pytest.approx(-1.0)
    assert pearson([1, 1, 1], [1, 2, 3]) == 0.0
    assert pearson([1, 2], [1]) == 0.0


def test_render_html_inlines_scene_and_has_no_external_scripts():
    scene = build_scene(max_bits=24)
    html = render_html(scene, title="probe title")
    assert "probe title" in html
    assert "__SCENE_JSON__" not in html and "__GENERATED_AT__" not in html
    assert "http://" not in html and "https://" not in html
    payload = html.split('type="application/json">')[1].split("</script>")[0]
    parsed = json.loads(payload)
    assert len(parsed["nodes"]) == len(scene.nodes)
    assert parsed["layout"] == scene.layout


def test_write_html_creates_file(tmp_path):
    out = write_html(build_scene(max_bits=16), tmp_path / "nested" / "viz.html")
    assert out.exists() and out.read_text().startswith("<!DOCTYPE html>")
