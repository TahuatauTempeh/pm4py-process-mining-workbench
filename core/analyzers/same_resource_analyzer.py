# general-purpose analyzer for repeated activity by the same identified resource
# inherits from RepeatedActivityAnalyzer to demonstrate multilevel inheritance and reuse

import pandas as pd

from core.analyzers.repeated_activity_analyzer import RepeatedActivityAnalyzer


class SameResourceAnalyzer(RepeatedActivityAnalyzer):
    """selects cases where one identified resource repeats a target activity at least N times."""

    _MISSING_RESOURCE_TOKENS = {"", "nan", "none", "null", "na", "n/a"}

    # constructor
    def __init__(
        self,
        activity_name,
        min_occurrences=2,
        lifecycle_filter="complete",
        custom_title=None,
    ):
        super().__init__(
            activity_name=activity_name,
            min_occurrences=min_occurrences,
            lifecycle_filter=lifecycle_filter,
            custom_title=custom_title,
        )

    # getters
    def get_default_title(self):
        return (
            f"Same-Resource Repeat ({self._min_occurrences}+): {self._activity_name}"
        )

    def get_rule_description(self):
        lifecycle_part = (
            f"with lifecycle '{self._lifecycle_filter}'"
            if self._lifecycle_filter.lower() != "any"
            else "(any lifecycle)"
        )
        return (
            f"Activity '{self._activity_name}' {lifecycle_part} occurs at least "
            f"{self._min_occurrences} time(s) by the SAME identified resource in one case. "
            "Missing/blank resources are excluded and never grouped together."
        )

    def get_parameters(self):
        base_parameters = super().get_parameters()
        base_parameters["require_same_resource"] = True
        return base_parameters

    # methods
    def _find_matches(self, event_log):
        case_column = event_log.get_case_column()
        resource_column = event_log.get_resource_column()

        if resource_column is None:
            notes = [
                "This event log does not contain a resource attribute; "
                "same-resource analysis cannot match any cases."
            ]
            return [], pd.DataFrame(), pd.DataFrame(), notes

        # reuse parent's activity + lifecycle selection logic
        target_events, notes = self._select_target_events(event_log)
        if target_events.empty:
            return [], pd.DataFrame(), pd.DataFrame(), notes

        events_with_resource = target_events.copy()
        cleaned_resource = (
            events_with_resource[resource_column]
            .fillna("")
            .astype(str)
            .str.strip()
        )
        valid_resource_mask = ~cleaned_resource.str.lower().isin(
            self._MISSING_RESOURCE_TOKENS
        )
        missing_resource_count = int((~valid_resource_mask).sum())

        if missing_resource_count > 0:
            notes.append(
                f"Excluded {missing_resource_count:,} event(s) with empty or missing resource "
                "so unidentified resources are never treated as the same resource."
            )

        events_with_resource = events_with_resource[valid_resource_mask].copy()
        events_with_resource["_clean_resource"] = cleaned_resource[valid_resource_mask]

        if events_with_resource.empty:
            return [], pd.DataFrame(), pd.DataFrame(), notes

        pair_counts = (
            events_with_resource.groupby([case_column, "_clean_resource"], sort=False)
            .size()
            .reset_index(name="resource_occurrences")
        )

        qualifying_pairs = pair_counts[
            pair_counts["resource_occurrences"] >= self._min_occurrences
        ]

        if qualifying_pairs.empty:
            return [], pd.DataFrame(), pd.DataFrame(), notes

        # summarize qualifying resources per case
        case_resource_summary = (
            qualifying_pairs.groupby(case_column, sort=False)
            .apply(
                lambda group: pd.Series({
                    "matching_resources": ", ".join(
                        f"{row['_clean_resource']} ({row['resource_occurrences']}x)"
                        for _, row in group.iterrows()
                    ),
                    "max_same_resource_count": int(group["resource_occurrences"].max()),
                }),
                include_groups=False,
            )
            .reset_index()
            .rename(columns={case_column: "case_id"})
        )

        matched_case_ids = case_resource_summary["case_id"].tolist()

        # keep only the events belonging to the qualifying (case_id, resource) pairs
        qualifying_pair_keys = set(
            zip(qualifying_pairs[case_column], qualifying_pairs["_clean_resource"])
        )
        evidence_mask = [
            (case_id, resource_id) in qualifying_pair_keys
            for case_id, resource_id in zip(
                events_with_resource[case_column],
                events_with_resource["_clean_resource"],
            )
        ]
        evidence_events = events_with_resource[evidence_mask]
        evidence_df = self._build_event_evidence_table(event_log, evidence_events)

        return matched_case_ids, case_resource_summary, evidence_df, notes
