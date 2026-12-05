# service for searching cases and inspecting full ordered event traces in O(1) time

import pandas as pd


class CaseExplorerService:
    """provides fast case search and trace-level event inspection for any EventLogData."""

    # methods
    def filter_cases_by_query(self, cases_df, search_query):
        """filter a case dataframe by case_id substring (case-insensitive)."""
        if cases_df is None or cases_df.empty:
            return pd.DataFrame()

        cleaned_query = (search_query or "").strip().lower()
        if not cleaned_query:
            return cases_df

        mask = cases_df["case_id"].astype(str).str.lower().str.contains(
            cleaned_query,
            regex=False,
        )
        return cases_df[mask].reset_index(drop=True)

    def get_case_trace(self, event_log, case_id):
        """return the ordered sequence of events for a single case_id in O(1) time."""
        activity_column = event_log.get_activity_column()
        timestamp_column = event_log.get_timestamp_column()
        lifecycle_column = event_log.get_lifecycle_column()
        resource_column = event_log.get_resource_column()

        trace_rows = event_log.get_case_slice(str(case_id))

        if trace_rows.empty:
            return pd.DataFrame(
                columns=["step", "timestamp", "activity", "lifecycle", "resource"]
            )

        trace_view = pd.DataFrame({
            "step": range(1, len(trace_rows) + 1),
            "timestamp": trace_rows[timestamp_column].astype(str).to_numpy(),
            "activity": trace_rows[activity_column].astype(str).to_numpy(),
            "lifecycle": (
                trace_rows[lifecycle_column].fillna("").astype(str).to_numpy()
                if lifecycle_column is not None
                else ""
            ),
            "resource": (
                trace_rows[resource_column].fillna("").astype(str).to_numpy()
                if resource_column is not None
                else ""
            ),
        })
        return trace_view

    def get_case_summary(self, event_log, case_id):
        """return start time, end time, duration, and event count for one case in O(1) time."""
        return event_log.get_case_summary_by_id(str(case_id))

    def get_evidence_for_case(self, analysis_result, case_id):
        """return evidence rows from an AnalysisResult belonging to a specific case in O(1) time."""
        if analysis_result is None:
            return pd.DataFrame()
        return analysis_result.get_evidence_for_case(str(case_id))
