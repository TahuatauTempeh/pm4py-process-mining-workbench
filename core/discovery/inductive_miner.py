# concrete process miner using pm4py's Inductive Miner (baseline noise_threshold = 0.0)

from core.discovery.base_miner import BaseProcessMiner


class InductiveProcessMiner(BaseProcessMiner):
    """discovers a petri net using pm4py.discover_petri_net_inductive."""

    # constructor
    def __init__(self, noise_threshold=0.0):
        threshold_value = float(noise_threshold)
        if threshold_value < 0.0 or threshold_value > 1.0:
            raise ValueError("noise_threshold must be between 0.0 and 1.0.")

        # attributes
        self._noise_threshold = threshold_value

    # getters
    def get_name(self):
        return "Inductive Miner"

    def get_noise_threshold(self):
        return self._noise_threshold

    def get_parameters(self):
        return {"noise_threshold": self._noise_threshold}

    # methods
    def _run_discovery(self, dataframe, case_column, activity_column, timestamp_column):
        import pm4py

        return pm4py.discover_petri_net_inductive(
            dataframe,
            noise_threshold=self._noise_threshold,
            activity_key=activity_column,
            timestamp_key=timestamp_column,
            case_id_key=case_column,
        )
