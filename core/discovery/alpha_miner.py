# concrete process miner using pm4py's Alpha Miner (default settings)

from core.discovery.base_miner import BaseProcessMiner


class AlphaProcessMiner(BaseProcessMiner):
    """discovers a petri net using pm4py.discover_petri_net_alpha with default parameters."""

    # getters
    def get_name(self):
        return "Alpha Miner"

    def get_parameters(self):
        return {"variant": "default"}

    # methods
    def _run_discovery(self, dataframe, case_column, activity_column, timestamp_column):
        import pm4py

        return pm4py.discover_petri_net_alpha(
            dataframe,
            activity_key=activity_column,
            timestamp_key=timestamp_column,
            case_id_key=case_column,
        )
