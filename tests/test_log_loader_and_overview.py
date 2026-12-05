# unit tests for EventLogLoader, LogOverviewCalculator, CaseExplorerService, and CSV exporters

import pandas as pd
import pytest

from core.analyzers.all_cases_analyzer import AllCasesAnalyzer
from core.case_explorer import CaseExplorerService
from core.exporter import CaseListCsvExporter, SummaryCsvExporter
from core.log_loader import EventLogLoader
from core.log_overview import LogOverviewCalculator
from tests.synthetic_log_builder import SyntheticLogBuilder


def test_load_plain_and_gzipped_xes_round_trip(tmp_path):
    builder = SyntheticLogBuilder()
    builder.add_event("C1", "Start", "2026-01-01 08:00:00+00:00", "complete", "R1")
    builder.add_event("C1", "End", "2026-01-02 08:00:00+00:00", "complete", "R2")
    builder.add_event("C2", "Start", "2026-01-03 10:00:00+00:00", "complete", "R1")
    builder.add_event("C2", "End", "2026-01-05 10:00:00+00:00", "complete", "R1")

    plain_path = str(tmp_path / "sample.xes")
    gz_path = str(tmp_path / "sample.xes.gz")
    builder.write_xes(plain_path, compress_gzip=False)
    builder.write_xes(gz_path, compress_gzip=True)

    loader = EventLogLoader()
    log_plain = loader.load_from_file(plain_path)
    log_gz = loader.load_from_file(gz_path)

    assert log_plain.get_total_cases() == 2
    assert log_plain.get_total_events() == 4
    assert log_gz.get_total_cases() == 2
    assert log_gz.get_total_events() == 4

    summary = LogOverviewCalculator().build_summary(log_plain)
    # C1 = 1 day, C2 = 2 days -> mean = 1.5 days
    assert summary["mean_cycle_time_days"] == pytest.approx(1.5, rel=1e-4)
    assert summary["has_lifecycle"] is True
    assert summary["has_resource"] is True


def test_missing_required_column_raises_clear_error():
    bad_df = pd.DataFrame({
        "case:concept:name": ["C1"],
        "concept:name": ["A"],
        # missing time:timestamp
    })
    loader = EventLogLoader()
    with pytest.raises(ValueError, match="Required attribute"):
        loader.prepare_dataframe(bad_df)


def test_timestamp_ties_preserve_original_file_order():
    builder = SyntheticLogBuilder()
    builder.add_event("C1", "First_Event", "2026-01-01 10:00:00+00:00")
    builder.add_event("C1", "Second_Event", "2026-01-01 10:00:00+00:00")
    builder.add_event("C1", "Third_Event", "2026-01-01 10:00:00+00:00")
    event_log = builder.build_event_log()

    trace = CaseExplorerService().get_case_trace(event_log, "C1")
    assert trace["activity"].tolist() == ["First_Event", "Second_Event", "Third_Event"]


def test_csv_exporters_write_valid_files(tmp_path):
    builder = SyntheticLogBuilder()
    builder.add_event("C1", "A", "2026-01-01 00:00:00+00:00")
    builder.add_event("C1", "B", "2026-01-02 00:00:00+00:00")
    event_log = builder.build_event_log()

    result = AllCasesAnalyzer().run(event_log)
    summary_csv = str(tmp_path / "summary.csv")
    cases_csv = str(tmp_path / "cases.csv")

    SummaryCsvExporter().export(result, summary_csv)
    CaseListCsvExporter().export(result, cases_csv)

    summary_df = pd.read_csv(summary_csv)
    cases_df = pd.read_csv(cases_csv)
    assert int(summary_df.loc[0, "Matched Cases"]) == 1
    assert cases_df.loc[0, "case_id"] == "C1"
