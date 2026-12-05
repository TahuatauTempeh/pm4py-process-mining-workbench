# handles reading, validating, and sorting xes event logs using pm4py
# supports both plain .xes files and gzip-compressed .xes.gz files

import gzip
import os
import shutil
import tempfile

import pandas as pd

from models.event_log_data import EventLogData


class EventLogLoader:
    """loads any valid xes or gzipped xes file into an EventLogData object."""

    # constructor
    def __init__(
        self,
        case_column="case:concept:name",
        activity_column="concept:name",
        timestamp_column="time:timestamp",
        lifecycle_column="lifecycle:transition",
        resource_column="org:resource",
    ):
        # attributes
        self._case_column = case_column
        self._activity_column = activity_column
        self._timestamp_column = timestamp_column
        self._lifecycle_column = lifecycle_column
        self._resource_column = resource_column
        self._order_column = "_original_event_order"

    # getters
    def get_required_columns(self):
        return [
            self._case_column,
            self._activity_column,
            self._timestamp_column,
        ]

    # methods
    def load_from_file(self, file_path, status_callback=None):
        """read, validate, and sort an xes event log into an EventLogData object."""
        if not file_path or not os.path.exists(file_path):
            raise FileNotFoundError(f"Event log file not found: {file_path}")

        is_gzip_file = self._is_gzip_file(file_path)
        if not is_gzip_file and not file_path.lower().endswith(".xes"):
            raise ValueError(
                "Unsupported file format. Please select a .xes or .xes.gz file."
            )

        raw_dataframe = self._read_xes_with_pm4py(
            file_path=file_path,
            is_gzip_file=is_gzip_file,
            status_callback=status_callback,
        )

        return self.prepare_dataframe(
            raw_dataframe=raw_dataframe,
            file_path=file_path,
            status_callback=status_callback,
        )

    def prepare_dataframe(self, raw_dataframe, file_path="in_memory.xes", status_callback=None):
        """validate columns, parse timestamps, and stably sort events per case."""
        self._validate_columns(raw_dataframe)

        prepared_df = raw_dataframe.copy()
        if self._order_column not in prepared_df.columns:
            prepared_df[self._order_column] = range(len(prepared_df))

        self._report_status(status_callback, "Parsing timestamps and sorting traces...")

        # ensure case id and activity are clean strings (while preserving true missing values)
        prepared_df[self._timestamp_column] = pd.to_datetime(
            prepared_df[self._timestamp_column],
            utc=True,
            errors="coerce",
        )

        row_count_before = len(prepared_df)
        prepared_df = prepared_df.dropna(
            subset=[self._case_column, self._timestamp_column]
        )
        dropped_row_count = row_count_before - len(prepared_df)

        if dropped_row_count > 0:
            self._report_status(
                status_callback,
                f"Dropped {dropped_row_count:,} row(s) missing case ID or valid timestamp.",
            )

        prepared_df[self._case_column] = prepared_df[self._case_column].astype(str)
        prepared_df[self._activity_column] = prepared_df[self._activity_column].astype(str)

        # mergesort keeps the original file order whenever two events share a timestamp
        prepared_df = prepared_df.sort_values(
            by=[self._case_column, self._timestamp_column, self._order_column],
            kind="mergesort",
        )
        prepared_df = prepared_df.reset_index(drop=True)

        self._report_status(status_callback, "Computing case durations and metadata...")
        event_log = EventLogData(
            dataframe=prepared_df,
            file_path=file_path,
            case_column=self._case_column,
            activity_column=self._activity_column,
            timestamp_column=self._timestamp_column,
            lifecycle_column=self._lifecycle_column,
            resource_column=self._resource_column,
            order_column=self._order_column,
            dropped_row_count=dropped_row_count,
        )

        self._report_status(
            status_callback,
            f"Loaded {event_log.get_total_cases():,} cases and {event_log.get_total_events():,} events.",
        )
        return event_log

    def _read_xes_with_pm4py(self, file_path, is_gzip_file, status_callback):
        """unpack gzip if needed and parse the xes file through pm4py."""
        import pm4py

        temp_xes_path = None
        target_path = file_path

        try:
            if is_gzip_file:
                self._report_status(status_callback, "Decompressing gzip event log...")
                file_descriptor, temp_xes_path = tempfile.mkstemp(suffix=".xes")
                os.close(file_descriptor)
                with gzip.open(file_path, "rb") as source_file:
                    with open(temp_xes_path, "wb") as output_file:
                        shutil.copyfileobj(source_file, output_file)
                target_path = temp_xes_path

            self._report_status(status_callback, "Reading XES event log with PM4Py...")
            try:
                loaded_log = pm4py.read_xes(target_path)
            except Exception as error:
                raise ValueError(f"PM4Py failed to parse the XES file: {error}") from error
        finally:
            if temp_xes_path is not None and os.path.exists(temp_xes_path):
                os.remove(temp_xes_path)

        raw_dataframe = pd.DataFrame(loaded_log)
        raw_dataframe[self._order_column] = range(len(raw_dataframe))
        return raw_dataframe

    def _validate_columns(self, dataframe):
        """ensure required event log attributes exist in the dataframe."""
        if dataframe.empty:
            raise ValueError("The loaded event log contains zero events.")

        missing_columns = [
            column_name
            for column_name in self.get_required_columns()
            if column_name not in dataframe.columns
        ]
        if missing_columns:
            available_columns = list(dataframe.columns)
            raise ValueError(
                f"Required attribute(s) missing: {missing_columns}. "
                f"Available attributes: {available_columns}"
            )

    @staticmethod
    def _is_gzip_file(file_path):
        """inspect the first two bytes to detect gzip compression regardless of filename."""
        with open(file_path, "rb") as binary_file:
            return binary_file.read(2) == b"\x1f\x8b"

    @staticmethod
    def _report_status(status_callback, message):
        if status_callback is not None:
            status_callback(message)
