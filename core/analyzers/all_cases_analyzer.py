# analyzer that summarizes all unique cases and overall cycle time in the active log

import pandas as pd

from core.analyzers.base_analyzer import BaseCaseAnalyzer


class AllCasesAnalyzer(BaseCaseAnalyzer):
    """selects every unique case in the event log to report total count and cycle time."""

    # constructor
    def __init__(self, custom_title=None):
        super().__init__(custom_title=custom_title)

    # getters
    def get_default_title(self):
        return "All Cases Summary"

    def get_rule_description(self):
        return (
            "Includes every unique case in the active event log; "
            "cycle time = last event timestamp - first event timestamp."
        )

    def get_parameters(self):
        return {"scope": "all_cases"}

    # methods
    def _find_matches(self, event_log):
        case_durations_df = event_log.get_case_durations()
        matched_case_ids = case_durations_df["case_id"].tolist()
        notes = [
            f"Evaluated all {len(matched_case_ids):,} unique cases from {event_log.get_file_name()}."
        ]
        return matched_case_ids, pd.DataFrame(), pd.DataFrame(), notes
