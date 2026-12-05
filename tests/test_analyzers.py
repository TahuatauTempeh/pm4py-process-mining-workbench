# unit tests covering all 8 required edge cases from Stage 1 Section 8
# plus general-purpose tests on a non-BPIC17 healthcare dataset

import pandas as pd
import pytest

from core.analyzers import (
    AllCasesAnalyzer,
    ContainsActivityAnalyzer,
    EndpointActivityAnalyzer,
    EventuallyFollowsAnalyzer,
    RepeatedActivityAnalyzer,
    SameResourceAnalyzer,
)
from core.log_loader import EventLogLoader
from tests.synthetic_log_builder import SyntheticLogBuilder


def _build_edge_case_log():
    """construct a synthetic log testing every edge case specified in Stage 1 Section 8."""
    builder = SyntheticLogBuilder()

    # Case 1: O_Accepted appears TWICE -> 11.7 C must count it once; duration = 2 days
    builder.add_event("CASE_DUP_ACCEPT", "A_Create", "2026-01-01 00:00:00+00:00", "complete", "U1")
    builder.add_event("CASE_DUP_ACCEPT", "O_Accepted", "2026-01-02 00:00:00+00:00", "complete", "U1")
    builder.add_event("CASE_DUP_ACCEPT", "O_Accepted", "2026-01-03 00:00:00+00:00", "complete", "U2")

    # Case 2: O_Cancelled in the MIDDLE, followed by other activity -> NOT 11.7 E;
    # later followed by O_Accepted (non-adjacent!) -> YES 11.22
    builder.add_event("CASE_CANCEL_THEN_ACCEPT", "O_Cancelled", "2026-01-01 00:00:00+00:00", "complete", "U1")
    builder.add_event("CASE_CANCEL_THEN_ACCEPT", "W_Call", "2026-01-01 12:00:00+00:00", "complete", "U1")
    builder.add_event("CASE_CANCEL_THEN_ACCEPT", "O_Accepted", "2026-01-02 00:00:00+00:00", "complete", "U2")

    # Case 3: Both O_Refused and O_Accepted -> passes BOTH contains filters;
    # O_Accepted precedes O_Cancelled with no O_Accepted after -> NOT 11.22, YES 11.7 E (ends with O_Cancelled)
    builder.add_event("CASE_BOTH_REFUSED_ACCEPTED", "O_Refused", "2026-01-01 00:00:00+00:00", "complete", "U1")
    builder.add_event("CASE_BOTH_REFUSED_ACCEPTED", "O_Accepted", "2026-01-02 00:00:00+00:00", "complete", "U1")
    builder.add_event("CASE_BOTH_REFUSED_ACCEPTED", "O_Cancelled", "2026-01-04 00:00:00+00:00", "complete", "U1")

    # Case 4: W_Assess Potential Fraud scheduled TWICE, completed ONCE -> NOT 11.15
    builder.add_event("CASE_SCHED_ONLY", "W_Assess potential fraud", "2026-01-01 00:00:00+00:00", "schedule", "U3")
    builder.add_event("CASE_SCHED_ONLY", "W_Assess potential fraud", "2026-01-01 01:00:00+00:00", "schedule", "U3")
    builder.add_event("CASE_SCHED_ONLY", "W_Assess potential fraud", "2026-01-01 02:00:00+00:00", "complete", "U3")

    # Case 5: Two complete by DIFFERENT resources -> YES 11.15, NO 11.18
    builder.add_event("CASE_DIFF_RES", "W_Assess potential fraud", "2026-01-01 00:00:00+00:00", "complete", "U4")
    builder.add_event("CASE_DIFF_RES", "W_Assess potential fraud", "2026-01-01 03:00:00+00:00", "complete", "U5")

    # Case 6: Two complete by SAME resource -> YES 11.15 and YES 11.18
    builder.add_event("CASE_SAME_RES", "W_Assess potential fraud", "2026-01-01 00:00:00+00:00", "complete", "U6")
    builder.add_event("CASE_SAME_RES", "W_Assess potential fraud", "2026-01-01 06:00:00+00:00", "complete", "U6")

    # Case 7: Two complete with EMPTY resources -> YES 11.15, NO 11.18 (blanks never grouped)
    builder.add_event("CASE_BLANK_RES", "W_Assess potential fraud", "2026-01-01 00:00:00+00:00", "complete", "")
    builder.add_event("CASE_BLANK_RES", "W_Assess potential fraud", "2026-01-01 06:00:00+00:00", "complete", "   ")

    return builder.build_event_log()


def test_contains_counts_duplicate_event_case_once_and_allows_overlap():
    event_log = _build_edge_case_log()

    accepted = ContainsActivityAnalyzer("O_Accepted").run(event_log)
    refused = ContainsActivityAnalyzer("O_Refused").run(event_log)

    accepted_ids = set(accepted.get_matched_cases_df()["case_id"])
    refused_ids = set(refused.get_matched_cases_df()["case_id"])

    assert accepted_ids == {
        "CASE_DUP_ACCEPT",
        "CASE_CANCEL_THEN_ACCEPT",
        "CASE_BOTH_REFUSED_ACCEPTED",
    }
    assert accepted.get_matched_case_count() == 3
    assert refused_ids == {"CASE_BOTH_REFUSED_ACCEPTED"}
    # Case with both O_Refused and O_Accepted qualifies for both contains queries
    assert "CASE_BOTH_REFUSED_ACCEPTED" in accepted_ids & refused_ids


def test_endpoint_only_matches_last_event_not_middle_event():
    event_log = _build_edge_case_log()

    canceled_end = EndpointActivityAnalyzer("O_Cancelled", position="last").run(event_log)
    matched_ids = set(canceled_end.get_matched_cases_df()["case_id"])

    assert matched_ids == {"CASE_BOTH_REFUSED_ACCEPTED"}
    assert "CASE_CANCEL_THEN_ACCEPT" not in matched_ids


def test_repeated_complete_and_same_resource_rules():
    event_log = _build_edge_case_log()

    repeated = RepeatedActivityAnalyzer(
        activity_name="W_Assess potential fraud",
        min_occurrences=2,
        lifecycle_filter="complete",
    ).run(event_log)

    same_res = SameResourceAnalyzer(
        activity_name="W_Assess potential fraud",
        min_occurrences=2,
        lifecycle_filter="complete",
    ).run(event_log)

    repeated_ids = set(repeated.get_matched_cases_df()["case_id"])
    same_res_ids = set(same_res.get_matched_cases_df()["case_id"])

    assert "CASE_SCHED_ONLY" not in repeated_ids
    assert repeated_ids == {"CASE_DIFF_RES", "CASE_SAME_RES", "CASE_BLANK_RES"}
    assert same_res_ids == {"CASE_SAME_RES"}
    assert "CASE_DIFF_RES" not in same_res_ids
    assert "CASE_BLANK_RES" not in same_res_ids


def test_eventually_follows_non_adjacent_and_reverse_order():
    event_log = _build_edge_case_log()

    follows = EventuallyFollowsAnalyzer("O_Cancelled", "O_Accepted").run(event_log)
    matched_ids = set(follows.get_matched_cases_df()["case_id"])

    assert matched_ids == {"CASE_CANCEL_THEN_ACCEPT"}
    assert "CASE_BOTH_REFUSED_ACCEPTED" not in matched_ids
    assert follows.get_total_case_count() == 7
    assert follows.get_percentage() == pytest.approx((1 / 7) * 100.0, rel=1e-4)

    evidence = follows.get_evidence_df()
    assert int(evidence.loc[0, "events_between"]) == 1


def test_analyzers_work_generically_on_different_dataset_without_lifecycle():
    """verify analyzers work on a sepsis-like healthcare log without lifecycle column."""
    sepsis_df = pd.DataFrame({
        "case:concept:name": ["P1", "P1", "P1", "P2", "P2", "P2"],
        "concept:name": [
            "ER Registration", "Leucocytes", "Release A",
            "ER Registration", "CRP", "Admission NC",
        ],
        "time:timestamp": [
            "2026-02-01 08:00:00+00:00",
            "2026-02-01 09:00:00+00:00",
            "2026-02-02 08:00:00+00:00",
            "2026-02-03 10:00:00+00:00",
            "2026-02-03 11:00:00+00:00",
            "2026-02-03 14:00:00+00:00",
        ],
    })
    sepsis_log = EventLogLoader().prepare_dataframe(sepsis_df, file_path="sepsis_mock.xes")

    assert sepsis_log.has_lifecycle() is False
    assert sepsis_log.has_resource() is False

    all_res = AllCasesAnalyzer().run(sepsis_log)
    assert all_res.get_matched_case_count() == 2

    end_release = EndpointActivityAnalyzer("Release A", position="last").run(sepsis_log)
    assert set(end_release.get_matched_cases_df()["case_id"]) == {"P1"}

    er_to_admission = EventuallyFollowsAnalyzer("ER Registration", "Admission NC").run(sepsis_log)
    assert set(er_to_admission.get_matched_cases_df()["case_id"]) == {"P2"}
