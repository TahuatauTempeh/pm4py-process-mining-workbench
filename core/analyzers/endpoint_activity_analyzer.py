# general-purpose analyzer for trace endpoint queries (first or last event, e.g. Exercise 11.7 E)

import pandas as pd

from core.analyzers.base_analyzer import BaseCaseAnalyzer


class EndpointActivityAnalyzer(BaseCaseAnalyzer):
    """selects cases whose first or last event matches a chosen activity."""

    # constructor
    def __init__(self, activity_name, position="last", custom_title=None):
        super().__init__(custom_title=custom_title)
        normalized_position = str(position).strip().lower()
        if normalized_position not in ("first", "last"):
            raise ValueError("position must be either 'first' or 'last'.")

        # attributes
        self._activity_name = str(activity_name).strip()
        self._position = normalized_position

    # getters
    def get_activity_name(self):
        return self._activity_name

    def get_position(self):
        return self._position

    def get_default_title(self):
        position_label = "Ends With" if self._position == "last" else "Starts With"
        return f"{position_label} Activity: {self._activity_name}"

    def get_rule_description(self):
        position_word = "LAST" if self._position == "last" else "FIRST"
        return (
            f"The {position_word} event in the ordered case trace has activity "
            f"'{self._activity_name}'."
        )

    def get_parameters(self):
        return {
            "activity_name": self._activity_name,
            "position": self._position,
        }

    # methods
    def _find_matches(self, event_log):
        dataframe = event_log.get_dataframe()
        case_column = event_log.get_case_column()
        activity_column = event_log.get_activity_column()
        timestamp_column = event_log.get_timestamp_column()

        grouped_cases = dataframe.groupby(case_column, sort=False)
        endpoint_events = (
            grouped_cases.tail(1)
            if self._position == "last"
            else grouped_cases.head(1)
        )

        matched_endpoints = endpoint_events[
            endpoint_events[activity_column] == self._activity_name
        ]

        notes = []
        if matched_endpoints.empty:
            notes.append(
                f"No cases have '{self._activity_name}' as their {self._position} event."
            )
            return [], pd.DataFrame(), pd.DataFrame(), notes

        extra_case_df = pd.DataFrame({
            "case_id": matched_endpoints[case_column].astype(str),
            "endpoint_activity": matched_endpoints[activity_column].astype(str),
            "endpoint_timestamp": matched_endpoints[timestamp_column].astype(str),
        }).reset_index(drop=True)

        matched_case_ids = extra_case_df["case_id"].tolist()
        evidence_df = self._build_event_evidence_table(event_log, matched_endpoints)
        notes.append(
            f"Checked the {self._position} event of all {event_log.get_total_cases():,} ordered traces."
        )
        return matched_case_ids, extra_case_df, evidence_df, notes
