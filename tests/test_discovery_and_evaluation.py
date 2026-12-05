# unit tests for Stage 2: Alpha Miner, Inductive Miner, Soundness, 4 quality metrics,
# and PNG/SVG Petri net rendering

import os

import pytest

from core.discovery import (
    AlphaProcessMiner,
    InductiveProcessMiner,
    MatplotlibPetriNetRenderer,
    PetriNetEvaluator,
)
from core.exporter import DiscoveryMetricsCsvExporter
from tests.synthetic_log_builder import SyntheticLogBuilder


def _build_sepsis_like_log():
    builder = SyntheticLogBuilder()
    traces = [
        ("P1", ["ER Registration", "ER Triage", "Leucocytes", "Admission NC", "Release A"]),
        ("P2", ["ER Registration", "ER Triage", "CRP", "Admission NC", "Release A"]),
        ("P3", ["ER Registration", "ER Triage", "Leucocytes", "CRP", "Release B"]),
        ("P4", ["ER Registration", "ER Triage", "Leucocytes", "Admission NC", "Release A"]),
    ]
    for case_index, (case_id, activities) in enumerate(traces):
        for step_index, activity in enumerate(activities):
            timestamp = f"2026-03-0{case_index + 1} {8 + step_index:02d}:00:00+00:00"
            builder.add_event(case_id, activity, timestamp, lifecycle="complete", resource="Nurse_A")
    return builder.build_event_log(file_name="sepsis_synthetic.xes")


@pytest.mark.parametrize(
    "miner",
    [
        AlphaProcessMiner(),
        InductiveProcessMiner(noise_threshold=0.0),
    ],
)
def test_discovery_soundness_metrics_and_rendering(miner, tmp_path):
    event_log = _build_sepsis_like_log()
    evaluator = PetriNetEvaluator()

    discovery_result = miner.discover(event_log)
    assert discovery_result.get_evaluated_cases() == 4
    assert discovery_result.get_evaluated_events() == 20
    assert discovery_result.get_place_count() > 0
    assert discovery_result.get_transition_count() > 0
    assert discovery_result.get_discovery_seconds() >= 0.0

    soundness = evaluator.check_soundness(discovery_result)
    assert soundness.get_status_label() in ("Sound", "Not Sound", "N/A")
    # verify tuple was properly unpacked into bool (never raw tuple)
    assert soundness.get_is_sound() in (True, False, None)

    metrics = evaluator.evaluate_quality(event_log, discovery_result)
    assert metrics.get_fitness() is not None
    assert 0.0 <= metrics.get_fitness() <= 1.0
    assert metrics.get_precision() is not None
    assert 0.0 <= metrics.get_precision() <= 1.0
    assert metrics.get_generalization() is not None
    assert 0.0 <= metrics.get_generalization() <= 1.0
    assert metrics.get_simplicity() is not None
    assert 0.0 <= metrics.get_simplicity() <= 1.0

    # verify PNG and SVG export using built-in Matplotlib renderer
    renderer = MatplotlibPetriNetRenderer()
    png_path = str(tmp_path / f"{miner.get_name().replace(' ', '_')}.png")
    svg_path = str(tmp_path / f"{miner.get_name().replace(' ', '_')}.svg")
    renderer.render_to_file(discovery_result, png_path)
    renderer.render_to_file(discovery_result, svg_path)

    assert os.path.exists(png_path) and os.path.getsize(png_path) > 1000
    assert os.path.exists(svg_path) and os.path.getsize(svg_path) > 1000

    # verify metrics CSV export
    csv_path = str(tmp_path / "metrics.csv")
    DiscoveryMetricsCsvExporter().export(discovery_result, csv_path)
    assert os.path.exists(csv_path) and os.path.getsize(csv_path) > 50


def test_case_subset_creation():
    event_log = _build_sepsis_like_log()
    subset = event_log.create_case_subset(2)
    assert subset.get_total_cases() == 2
    assert "subset: 2 cases" in subset.get_file_name()
