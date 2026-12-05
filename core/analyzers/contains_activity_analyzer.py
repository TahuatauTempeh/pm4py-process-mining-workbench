# general-purpose analyzer for "case contains activity" queries (e.g. Exercise 11.7 C & D)

import pandas as pd

from core.analyzers.base_analyzer import BaseCaseAnalyzer


class ContainsActivityAnalyzer(BaseCaseAnalyzer):
    """selects cases containing at least one occurrence of a chosen activity."""

    # constructor
    def __init__(self, activity_name, lifecycle_filter="any", custom_title=None):
        super().__init__(custom_title=custom_title)
        # attributes
        self._activity_name = str(activity_name).strip()
        self._lifecycle_filter = str(lifecycle_filter).strip() if lifecycle_filter else "any"

    # getters
    def get_activity_name(self):
        return self._activity_name

    def get_lifecycle_filter(self):
        return self._lifecycle_filter

    def get_default_title(self):
        return f"Contains Activity: {self._activity_name}"

    def get_rule_description(self):
        if self._lifecycle_filter.lower() == "any":
            return (
                f"Case contains at least one event with activity '{self._activity_name}'. "
                "Each matching case is counted once regardless of how many times the event repeats."
            )
        return (
            f"Case contains at least one event with activity '{self._activity_name}' "
            f"and lifecycle '{self._lifecycle_filter}'."
        )

    def get_parameters(self):
        return {
            "activity_name": self._activity_name,
            "lifecycle_filter": self._lifecycle_filter,
        }

    # methods
    def _find_matches(self, event_log):
        dataframe = event_log.get_dataframe()
        case_column = event_log.get_case_column()
        activity_column = event_log.get_activity_column()
        lifecycle_column = event_log.get_lifecycle_column()

        notes = []
        event_mask = dataframe[activity_column] == self._activity_name

        if self._lifecycle_filter.lower() != "any":
            if lifecycle_column is not None:
                lifecycle_values = (
                    dataframe[lifecycle_column].fillna("").astype(str).str.strip().str.lower()
                )
                event_mask = event_mask & (lifecycle_values == self._lifecycle_filter.lower())
            else:
                notes.append(
                    f"Lifecycle filter '{self._lifecycle_filter}' was requested, "
                    "but this log has no lifecycle column; matching by activity name only."
                )

        matched_events = dataframe[event_mask]
        if matched_events.empty:
            notes.append(f"No events matched activity '{self._activity_name}'.")
            return [], pd.DataFrame(), pd.DataFrame(), notes

        occurrence_counts = (
            matched_events.groupby(case_column, sort=False)
            .size()
            .reset_index(name="matching_events")
            .rename(columns={case_column: "case_id"})
        )

        matched_case_ids = occurrence_counts["case_id"].tolist()
        evidence_df = self._build_event_evidence_table(event_log, matched_events)
        notes.append(
            f"Matched {len(matched_case_ids):,} unique cases from "
            f"{len(matched_events):,} matching event(s)."
        )
        return matched_case_ids, occurrence_counts, evidence_df, notes
