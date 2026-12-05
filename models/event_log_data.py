# encapsulated container for a loaded and prepared event log
# stores the dataframe, column mapping, metadata, cached case durations,
# and an O(1) slice index for instant case trace lookups

import os
import numpy as np
import pandas as pd


class EventLogData:
    """encapsulates a validated event log dataframe and its schema mapping."""

    # constructor
    def __init__(
        self,
        dataframe,
        file_path,
        case_column="case:concept:name",
        activity_column="concept:name",
        timestamp_column="time:timestamp",
        lifecycle_column="lifecycle:transition",
        resource_column="org:resource",
        order_column="_original_event_order",
        dropped_row_count=0,
    ):
        # attributes
        self._dataframe = dataframe
        self._file_path = file_path
        self._case_column = case_column
        self._activity_column = activity_column
        self._timestamp_column = timestamp_column
        self._lifecycle_column = lifecycle_column if lifecycle_column in dataframe.columns else None
        self._resource_column = resource_column if resource_column in dataframe.columns else None
        self._order_column = order_column
        self._dropped_row_count = dropped_row_count

        # precompute lightweight caches once on load so UI interactions stay O(1)
        self._unique_activities = self._compute_unique_values(self._activity_column)
        self._unique_lifecycles = (
            self._compute_unique_values(self._lifecycle_column)
            if self._lifecycle_column is not None
            else []
        )
        self._case_durations_df = self._compute_case_durations()
        self._case_slice_index = self._build_case_slice_index()
        self._case_row_index = {
            case_id: idx
            for idx, case_id in enumerate(self._case_durations_df["case_id"].tolist())
        }
        self._cached_overview = None

    # getters
    def get_dataframe(self):
        return self._dataframe

    def get_file_path(self):
        return self._file_path

    def get_file_name(self):
        return os.path.basename(self._file_path) if self._file_path else "Untitled Log"

    def get_case_column(self):
        return self._case_column

    def get_activity_column(self):
        return self._activity_column

    def get_timestamp_column(self):
        return self._timestamp_column

    def get_lifecycle_column(self):
        return self._lifecycle_column

    def get_resource_column(self):
        return self._resource_column

    def get_order_column(self):
        return self._order_column

    def get_dropped_row_count(self):
        return self._dropped_row_count

    def has_lifecycle(self):
        return self._lifecycle_column is not None

    def has_resource(self):
        return self._resource_column is not None

    def get_available_columns(self):
        return [
            column_name
            for column_name in self._dataframe.columns
            if column_name != self._order_column
        ]

    def get_total_cases(self):
        return int(len(self._case_durations_df))

    def get_total_events(self):
        return int(len(self._dataframe))

    def get_unique_activities(self):
        return list(self._unique_activities)

    def get_unique_lifecycles(self):
        return list(self._unique_lifecycles)

    def get_case_durations(self):
        return self._case_durations_df.copy()

    def get_case_durations_ref(self):
        """return read-only reference to cached case durations without copying."""
        return self._case_durations_df

    def get_cached_overview(self):
        return self._cached_overview

    # setters
    def set_cached_overview(self, overview_payload):
        self._cached_overview = overview_payload

    # methods
    def get_case_slice(self, case_id):
        """return all ordered event rows for case_id in O(1) time via slice index."""
        bounds = self._case_slice_index.get(str(case_id))
        if bounds is None:
            return self._dataframe.iloc[0:0]
        start_pos, end_pos = bounds
        return self._dataframe.iloc[start_pos:end_pos]

    def get_case_summary_by_id(self, case_id):
        """return summary dict for a single case_id in O(1) time."""
        row_idx = self._case_row_index.get(str(case_id))
        if row_idx is None:
            return None

        row = self._case_durations_df.iloc[row_idx]
        return {
            "case_id": str(row["case_id"]),
            "start_time": str(row["start_time"]),
            "end_time": str(row["end_time"]),
            "duration_days": float(row["duration_days"]),
            "duration_hours": float(row["duration_seconds"]) / 3600.0,
            "event_count": int(row["event_count"]),
        }

    def create_case_subset(self, max_cases):
        """return a new EventLogData containing only the first N unique cases."""
        if max_cases is None or max_cases <= 0:
            raise ValueError("max_cases must be a positive integer.")

        all_case_ids = self._case_durations_df["case_id"].tolist()
        if max_cases >= len(all_case_ids):
            return self

        selected_case_ids = set(all_case_ids[:max_cases])
        subset_df = self._dataframe[
            self._dataframe[self._case_column].isin(selected_case_ids)
        ].copy()
        subset_df = subset_df.reset_index(drop=True)

        return EventLogData(
            dataframe=subset_df,
            file_path=f"{self._file_path} [subset: {max_cases} cases]",
            case_column=self._case_column,
            activity_column=self._activity_column,
            timestamp_column=self._timestamp_column,
            lifecycle_column=self._lifecycle_column,
            resource_column=self._resource_column,
            order_column=self._order_column,
            dropped_row_count=self._dropped_row_count,
        )

    def _compute_unique_values(self, column_name):
        if self._dataframe.empty or column_name not in self._dataframe.columns:
            return []
        values = self._dataframe[column_name].dropna().astype(str)
        return sorted(values.unique().tolist())

    def _build_case_slice_index(self):
        """map each case_id to its contiguous (start_pos, end_pos) slice in O(N) once."""
        if self._dataframe.empty:
            return {}

        case_values = self._dataframe[self._case_column].to_numpy()
        total_rows = len(case_values)
        if total_rows == 0:
            return {}

        # dataframe is sorted by case_column, so boundaries mark contiguous blocks
        change_mask = np.empty(total_rows, dtype=bool)
        change_mask[0] = True
        change_mask[1:] = case_values[1:] != case_values[:-1]
        starts = np.flatnonzero(change_mask)
        ends = np.empty_like(starts)
        ends[:-1] = starts[1:]
        ends[-1] = total_rows

        slice_index = {}
        for start_pos, end_pos in zip(starts.tolist(), ends.tolist()):
            case_key = str(case_values[start_pos])
            # if a dataframe wasn't contiguous (rare manual input), keep full span safely
            if case_key not in slice_index:
                slice_index[case_key] = (start_pos, end_pos)
            else:
                prev_start, _prev_end = slice_index[case_key]
                slice_index[case_key] = (prev_start, end_pos)
        return slice_index

    def _compute_case_durations(self):
        """compute start time, end time, duration in days, and event count per case."""
        if self._dataframe.empty:
            return pd.DataFrame(
                columns=[
                    "case_id",
                    "start_time",
                    "end_time",
                    "duration_seconds",
                    "duration_days",
                    "event_count",
                ]
            )

        grouped_cases = self._dataframe.groupby(self._case_column, sort=False)
        case_summary = grouped_cases[self._timestamp_column].agg(
            start_time="min",
            end_time="max",
            event_count="count",
        )
        case_summary = case_summary.reset_index().rename(
            columns={self._case_column: "case_id"}
        )

        duration_delta = case_summary["end_time"] - case_summary["start_time"]
        case_summary["duration_seconds"] = duration_delta.dt.total_seconds()
        case_summary["duration_days"] = case_summary["duration_seconds"] / 86400.0
        return case_summary
