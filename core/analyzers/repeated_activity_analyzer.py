# general-purpose analyzer for repeated activity occurrences with lifecycle filtering
# covers Exercise 11.15 and serves as the parent class for SameResourceAnalyzer

import pandas as pd

from core.analyzers.base_analyzer import BaseCaseAnalyzer


class RepeatedActivityAnalyzer(BaseCaseAnalyzer):
    """selects cases where a target activity occurs at least N times (optionally lifecycle-filtered)."""

    # constructor
    def __init__(
        self,
        activity_name,
        min_occurrences=2,
        lifecycle_filter="complete",
        custom_title=None,
    ):
        super().__init__(custom_title=custom_title)
        if int(min_occurrences) < 1:
            raise ValueError("min_occurrences must be at least 1.")

        # attributes
        self._activity_name = str(activity_name).strip()
        self._min_occurrences = int(min_occurrences)
        self._lifecycle_filter = str(lifecycle_filter).strip() if lifecycle_filter else "any"

    # getters
    def get_activity_name(self):
        return self._activity_name

    def get_min_occurrences(self):
        return self._min_occurrences

    def get_lifecycle_filter(self):
        return self._lifecycle_filter

    def get_default_title(self):
        return f"Repeated Activity ({self._min_occurrences}+): {self._activity_name}"

    def get_rule_description(self):
        if self._lifecycle_filter.lower() == "any":
            return (
                f"Activity '{self._activity_name}' occurs at least {self._min_occurrences} time(s) "
                "in a single case (any lifecycle status)."
            )
        return (
            f"Activity '{self._activity_name}' has at least {self._min_occurrences} occurrence(s) "
            f"with lifecycle '{self._lifecycle_filter}' in a single case."
        )

    def get_parameters(self):
        return {
            "activity_name": self._activity_name,
            "min_occurrences": self._min_occurrences,
            "lifecycle_filter": self._lifecycle_filter,
        }

    # methods
    def _select_target_events(self, event_log):
        """filter events matching the target activity and lifecycle rule.

        shared protected helper reused by subclasses such as SameResourceAnalyzer.
        """
        dataframe = event_log.get_dataframe()
        activity_column = event_log.get_activity_column()
        lifecycle_column = event_log.get_lifecycle_column()

        notes = []
        activity_events = dataframe[dataframe[activity_column] == self._activity_name]

        if activity_events.empty:
            notes.append(f"Activity '{self._activity_name}' does not appear in this log.")
            return activity_events, notes

        if self._lifecycle_filter.lower() == "any":
            notes.append(
                f"Found {len(activity_events):,} event(s) for '{self._activity_name}' (all lifecycles)."
            )
            return activity_events, notes

        if lifecycle_column is None:
            notes.append(
                f"Lifecycle column is absent in this dataset; lifecycle filter "
                f"'{self._lifecycle_filter}' could not be enforced and all "
                f"{len(activity_events):,} event(s) for '{self._activity_name}' were kept."
            )
            return activity_events, notes

        lifecycle_values = (
            activity_events[lifecycle_column]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.lower()
        )
        filtered_events = activity_events[
            lifecycle_values == self._lifecycle_filter.lower()
        ]
        excluded_count = len(activity_events) - len(filtered_events)

        notes.append(
            f"Lifecycle '{self._lifecycle_filter}' applied on column '{lifecycle_column}': "
            f"kept {len(filtered_events):,} event(s), excluded {excluded_count:,} non-matching event(s)."
        )
        return filtered_events, notes

    def _find_matches(self, event_log):
        case_column = event_log.get_case_column()
        target_events, notes = self._select_target_events(event_log)

        if target_events.empty:
            return [], pd.DataFrame(), pd.DataFrame(), notes

        per_case_counts = (
            target_events.groupby(case_column, sort=False)
            .size()
            .reset_index(name="occurrence_count")
            .rename(columns={case_column: "case_id"})
        )

        qualifying_cases = per_case_counts[
            per_case_counts["occurrence_count"] >= self._min_occurrences
        ].reset_index(drop=True)

        matched_case_ids = qualifying_cases["case_id"].tolist()
        matched_set = set(matched_case_ids)

        evidence_events = target_events[target_events[case_column].isin(matched_set)]
        evidence_df = self._build_event_evidence_table(event_log, evidence_events)

        return matched_case_ids, qualifying_cases, evidence_df, notes
