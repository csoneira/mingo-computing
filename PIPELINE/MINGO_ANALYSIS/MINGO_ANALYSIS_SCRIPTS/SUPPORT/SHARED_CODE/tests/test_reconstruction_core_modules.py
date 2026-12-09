"""Regression coverage for the extracted numerical and artifact contracts."""
from itertools import combinations

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import (
    empty_acquisition, reconstruction_artifact, reconstruction_vertex_cover, step1_shared,
)


def test_legacy_reexports_are_the_same_implementations():
    for name in (
        "ACQUISITION_EXPOSURE_COLUMNS", "acquisition_exposure_intervals",
        "atomic_write_parquet", "capture_event_population", "require_event_ids",
        "reconstruction_input_metadata", "stamp_acquisition_exposure",
        "stamp_reconstruction_artifact", "validate_event_population",
    ):
        assert getattr(step1_shared, name) is getattr(reconstruction_artifact, name)
    assert empty_acquisition.acquisition_envelope is reconstruction_artifact.acquisition_envelope
    assert empty_acquisition.ENVELOPE == reconstruction_artifact.ENVELOPE
    assert step1_shared.select_exact_minimum_vertex_cover is reconstruction_vertex_cover.select_exact_minimum_vertex_cover


def test_minimum_vertex_cover_against_exhaustive_four_vertex_graphs():
    solver = reconstruction_vertex_cover.select_exact_minimum_vertex_cover
    vertices = tuple(range(4))
    all_pairs = tuple(combinations(vertices, 2))
    candidates = [c for size in range(5) for c in combinations(vertices, size)]
    for mask in range(1 << len(all_pairs)):
        edges = [(a, b, float(1 << i)) for i, (a, b) in enumerate(all_pairs) if mask & (1 << i)]
        def rank(candidate):
            degree = sum(int(a in candidate) + int(b in candidate) for a, b, _ in edges)
            severity = sum((int(a in candidate) + int(b in candidate)) * w for a, b, w in edges)
            return len(candidate), -degree, -severity, candidate
        covers = [c for c in candidates if all(a in c or b in c for a, b, _ in edges)]
        expected = list(min(covers, key=rank))
        assert solver(edges, lambda v: (v,)) == expected
        assert solver(list(reversed(edges)), lambda v: (v,)) == expected
