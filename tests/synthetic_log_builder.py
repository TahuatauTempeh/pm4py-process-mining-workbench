# helper class for constructing synthetic event logs (in-memory or as real .xes / .xes.gz files)

import gzip
import os

import pandas as pd

from core.log_loader import EventLogLoader


class SyntheticLogBuilder:
    """fluent builder for creating clean synthetic event logs for unit testing."""

    # constructor
    def __init__(self):
        # attributes
        self._rows = []

    # methods
    def add_event(
        self,
        case_id,
        activity,
        timestamp,
        lifecycle="complete",
        resource="User_1",
    ):
        row = {
            "case:concept:name": case_id,
            "concept:name": activity,
            "time:timestamp": timestamp,
        }
        if lifecycle is not None:
            row["lifecycle:transition"] = lifecycle
        if resource is not None:
            row["org:resource"] = resource
        self._rows.append(row)
        return self

    def build_dataframe(self):
        return pd.DataFrame(self._rows)

    def build_event_log(self, file_name="synthetic.xes"):
        loader = EventLogLoader()
        return loader.prepare_dataframe(self.build_dataframe(), file_path=file_name)

    def write_xes(self, output_path, compress_gzip=False):
        import pm4py

        dataframe = self.build_dataframe()
        dataframe["time:timestamp"] = pd.to_datetime(dataframe["time:timestamp"], utc=True)

        if not compress_gzip:
            pm4py.write_xes(dataframe, output_path)
            return output_path

        plain_xes_path = output_path + ".plain.xes"
        try:
            pm4py.write_xes(dataframe, plain_xes_path)
            with open(plain_xes_path, "rb") as src, gzip.open(output_path, "wb") as dst:
                dst.write(src.read())
        finally:
            if os.path.exists(plain_xes_path):
                os.remove(plain_xes_path)
        return output_path
