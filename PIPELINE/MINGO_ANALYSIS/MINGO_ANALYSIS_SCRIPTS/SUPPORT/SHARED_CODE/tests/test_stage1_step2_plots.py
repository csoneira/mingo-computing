"""Scientific plot regression: compare displayed arrays, not pixels."""
import copy

import numpy as np

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_plots import (
    iter_acquisition_figures, render_acquisition_plots,
)


def test_activation_uses_published_joint_counts_and_masks_missing_denominator():
    result = {"channel_activation": {"labels": ["A", "B", "C"],
              "clean": {"joint_counts": [[4, 2, 0], [2, 2, 0], [0, 0, 0]]}}}
    [(name, fig)] = list(iter_acquisition_figures(result, ("activation",)))
    assert name == "activation_clean"
    shown = fig.axes[0].images[0].get_array()
    np.testing.assert_array_equal(shown[:2], [[1, .5, 0], [1, 1, 0]])
    assert np.ma.getmaskarray(shown)[2].all()


def test_migration_uses_exact_counts_and_keeps_empty_combination():
    result = {"topology": {"plane_labels": [0, 1],
              "plane_counts": {"raw": {"0": 2, "1": 3}},
              "migration_counts": {"raw__clean": [[2, 0], [1, 2]]}}}
    figures = dict(iter_acquisition_figures(result, ("topology",)))
    np.testing.assert_array_equal(figures["migration_raw__clean"].axes[0].images[0].get_array(),
                                  [[2, 0], [1, 2]])
    assert [p.get_height() for p in figures["topology_raw"].axes[0].patches] == [2, 3]


def test_efficiency_plot_preserves_missing_bins_and_fraction_units():
    row = {}
    for i, (x, e, n) in enumerate([(0, .8, 10), (1, None, 0), (2, .5, 4)]):
        prefix = f"efficiency_vector_p1_x_bin_{i:03d}"
        row.update({f"{prefix}_center_mm": x, f"{prefix}_eff": e, f"{prefix}_n_denom": n})
    result = {"efficiency_status": {"available": True}, "efficiency": row}
    [(name, fig)] = list(iter_acquisition_figures(result, ("efficiency",)))
    assert name == "efficiency_x"
    np.testing.assert_allclose(fig.axes[0].lines[0].get_ydata(), [.8, np.nan, .5])
    assert not list(iter_acquisition_figures({"efficiency_status": {"available": False}},
                                             ("efficiency",)))


def test_render_does_not_mutate_result(tmp_path):
    result = {"fit_counts": {"track_fit_attempted": 4, "track_fit_successful": 3}}
    before = copy.deepcopy(result)
    paths = render_acquisition_plots(result, tmp_path, ("fit",))
    assert paths == [tmp_path / "fit_counts.png"]
    assert paths[0].read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert result == before

def test_plot_freshness_is_independent_of_numerical_publication(tmp_path):
    import json
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_plots import (
        plot_signature, plots_current, publish_plots,
    )
    numerical = tmp_path / "derived.json"
    numerical.write_text(json.dumps({"fit_counts": {"track_fit_attempted": 4}}))
    settings = {"families": ["fit"], "include_by_tt": False}
    before = numerical.read_bytes()
    signature = plot_signature(numerical, settings)
    output = tmp_path / "plots"
    assert not plots_current(output, signature)
    assert publish_plots(numerical, output, settings, signature) == 1
    assert plots_current(output, signature)
    assert numerical.read_bytes() == before
    (output / "fit_counts.png").unlink()
    assert not plots_current(output, signature)
    assert publish_plots(numerical, output, settings, signature) == 1
    new_settings = {"families": [], "include_by_tt": False}
    new_signature = plot_signature(numerical, new_settings)
    assert not plots_current(output, new_signature)
    assert publish_plots(numerical, output, new_settings, new_signature) == 0
    assert not (output / "fit_counts.png").exists()
    assert plots_current(output, new_signature)

def test_legacy_required_tt_panels_do_not_change_primary_metadata_groups():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_activation import _variant
    labels = np.repeat([12, 13, 14, 23, 24, 34, 124, 134], [40, 39, 38, 37, 36, 35, 1, 2])
    activity = np.ones(len(labels), dtype=np.uint32)
    result = _variant(activity, labels)
    assert result["selected_tts"] == [12, 13, 14, 23, 24, 34]
    assert result["plot_tts"] == [124, 134, 12, 13, 14, 23]
    assert result["additional_plot_by_tt"]["124"]["event_count"] == 1
    assert result["additional_plot_by_tt"]["134"]["event_count"] == 2
