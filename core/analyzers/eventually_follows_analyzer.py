# general-purpose analyzer for "Activity A eventually followed by Activity B" (Exercise 11.22)

import pandas as pd

from core.analyzers.base_analyzer import BaseCaseAnalyzer


class EventuallyFollowsAnalyzer(BaseCaseAnalyzer):
    """selects cases where first_activity occurs at an earlier trace position than second_activity."""

    # constructor
    def __init__(
        self,
        first_activity,
        second_activity,
        lifecycle_filter="any",
        custom_title=None,
    ):
        super().__init__(custom_title=custom_title)
        # attributes
        self._first_activity = str(first_activity).strip()
        self._second_activity = str(second_activity).strip()
        self._lifecycle_filter = str(lifecycle_filter).strip() if lifecycle_filter else "any"

    # getters
    def get_first_activity(self):
        return self._first_activity

    def get_second_activity(self):
        return self._second_activity

    def get_lifecycle_filter(self):
        return self._lifecycle_filter

    def get_default_title(self):
        return f"Eventually Follows: {self._first_activity} -> {self._second_activity}"

    def get_rule_description(self):
        return (
            f"Exists trace positions i < j where event i is '{self._first_activity}' and "
            f"event j is '{self._second_activity}' (events do not need to be adjacent). "
            "Percentage denominator is the total number of unique cases in the active log."
        )

    def get_parameters(self):
        return {
            "first_activity": self._first_activity,
            "second_activity": self._second_activity,
            "lifecycle_filter": self._lifecycle_filter,
        }

    # methods
    def _find_matches(self, event_log):
        dataframe = event_log.get_dataframe()
        case_column = event_log.get_case_column()
        activity_column = event_log.get_activity_column()
        timestamp_column = event_log.get_timestamp_column()
        lifecycle_column = event_log.get_lifecycle_column()

        notes = []
        relevant_mask = dataframe[activity_column].isin(
            [self._first_activity, self._second_activity]
        )

        if self._lifecycle_filter.lower() != "any":
            if lifecycle_column is not None:
                lifecycle_values = (
                    dataframe[lifecycle_column]
                    .fillna("")
                    .astype(str)
                    .str.strip()
                    .str.lower()
                )
                relevant_mask = relevant_mask & (
                    lifecycle_values == self._lifecycle_filter.lower()
                )
            else:
                notes.append(
                    f"Lifecycle filter '{self._lifecycle_filter}' was requested, "
                    "but this log has no lifecycle column; matching by activity name only."
                )

        relevant_events = dataframe[relevant_mask].copy()
        if relevant_events.empty:
            notes.append(
                f"Neither '{self._first_activity}' nor '{self._second_activity}' matched."
            )
            return [], pd.DataFrame(), pd.DataFrame(), notes

        # dataframe is stably sorted by [case, timestamp, original_order],
        # so dataframe index order equals within-case trace order
        relevant_events["_global_pos"] = relevant_events.index

        first_events = relevant_events[
            relevant_events[activity_column] == self._first_activity
        ]
        second_events = relevant_events[
            relevant_events[activity_column] == self._second_activity
        ]

        if first_events.empty or second_events.empty:
            notes.append("One or both target activities did not occur in the active log.")
            return [], pd.DataFrame(), pd.DataFrame(), notes

        # earliest occurrence of first_activity vs latest occurrence of second_activity per case
        earliest_first = (
            first_events.groupby(case_column, sort=False)
            .first()
            .reset_index()[[case_column, "_global_pos", timestamp_column]]
            .rename(columns={
                case_column: "case_id",
                "_global_pos": "first_global_pos",
                timestamp_column: "first_event_time",
            })
        )

        latest_second = (
            second_events.groupby(case_column, sort=False)
            .last()
            .reset_index()[[case_column, "_global_pos", timestamp_column]]
            .rename(columns={
                case_column: "case_id",
                "_global_pos": "second_global_pos",
                timestamp_column: "second_event_time",
            })
        )

        paired = earliest_first.merge(latest_second, on="case_id", how="inner")
        matched_pairs = paired[
            paired["first_global_pos"] < paired["second_global_pos"]
        ].copy()

        if matched_pairs.empty:
            notes.append(
                f"No case had '{self._first_activity}' followed later by '{self._second_activity}'."
            )
            return [], pd.DataFrame(), pd.DataFrame(), notes

        # compute 1-based trace step indices for witness evidence
        case_start_indices = (
            dataframe.groupby(case_column, sort=False)
            .apply(lambda group: group.index[0], include_groups=False)
            .to_dict()
        )
        matched_pairs["case_start_pos"] = matched_pairs["case_id"].map(case_start_indices)
        matched_pairs["first_step"] = (
            matched_pairs["first_global_pos"] - matched_pairs["case_start_pos"] + 1
        )
        matched_pairs["second_step"] = (
            matched_pairs["second_global_pos"] - matched_pairs["case_start_pos"] + 1
        )
        matched_pairs["events_between"] = (
            matched_pairs["second_step"] - matched_pairs["first_step"] - 1
        )

        extra_case_df = pd.DataFrame({
            "case_id": matched_pairs["case_id"].astype(str),
            "first_step": matched_pairs["first_step"].astype(int),
            "first_event_time": matched_pairs["first_event_time"].astype(str),
            "second_step": matched_pairs["second_step"].astype(int),
            "second_event_time": matched_pairs["second_event_time"].astype(str),
            "events_between": matched_pairs["events_between"].astype(int),
        }).reset_index(drop=True)

        evidence_df = pd.DataFrame({
            "case_id": matched_pairs["case_id"].astype(str),
            "first_activity": self._first_activity,
            "first_step": matched_pairs["first_step"].astype(int),
            "first_timestamp": matched_pairs["first_event_time"].astype(str),
            "second_activity": self._second_activity,
            "second_step": matched_pairs["second_step"].astype(int),
            "second_timestamp": matched_pairs["second_event_time"].astype(str),
            "events_between": matched_pairs["events_between"].astype(int),
        }).reset_index(drop=True)

        matched_case_ids = extra_case_df["case_id"].tolist()
        notes.append(
            f"Trace-level ordering evaluated across all {event_log.get_total_cases():,} cases "
            f"(denominator = {event_log.get_total_cases():,})."
        )
        return matched_case_ids, extra_case_df, evidence_df, notes
