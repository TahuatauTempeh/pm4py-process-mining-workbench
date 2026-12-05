# abstract exporter hierarchy for saving analysis and discovery results to csv

from abc import ABC, abstractmethod
import os

import pandas as pd


class BaseExporter(ABC):
    """abstract base class for exporting structured results to disk."""

    # methods
    @abstractmethod
    def export(self, data, output_path):
        """write the provided data to output_path and return the saved file path."""

    def _prepare_output_path(self, output_path):
        if not output_path:
            raise ValueError("Output file path cannot be empty.")

        parent_directory = os.path.dirname(os.path.abspath(output_path))
        if parent_directory and not os.path.exists(parent_directory):
            os.makedirs(parent_directory, exist_ok=True)
        return output_path


class SummaryCsvExporter(BaseExporter):
    """exports one or more AnalysisResult summaries into a single csv file."""

    # methods
    def export(self, data, output_path):
        target_path = self._prepare_output_path(output_path)

        results_list = data if isinstance(data, list) else [data]
        summary_rows = [result.to_summary_dict() for result in results_list]
        summary_df = pd.DataFrame(summary_rows)
        summary_df.to_csv(target_path, index=False)
        return target_path


class CaseListCsvExporter(BaseExporter):
    """exports the matched cases (and optional evidence) of an AnalysisResult to csv."""

    # methods
    def export(self, data, output_path):
        target_path = self._prepare_output_path(output_path)
        matched_cases_df = data.get_matched_cases_df()
        matched_cases_df.to_csv(target_path, index=False)
        return target_path


class DiscoveryMetricsCsvExporter(BaseExporter):
    """exports discovery metadata, soundness, and quality metrics to csv."""

    # methods
    def export(self, data, output_path):
        target_path = self._prepare_output_path(output_path)
        soundness = data.get_soundness_result()
        metrics = data.get_quality_metrics()

        row = {
            "Algorithm": data.get_algorithm_name(),
            "Dataset": data.get_dataset_label(),
            "Parameters": str(data.get_parameters()),
            "Evaluated Cases": data.get_evaluated_cases(),
            "Evaluated Events": data.get_evaluated_events(),
            "Discovery Time (s)": round(data.get_discovery_seconds(), 4),
            "PM4Py Version": data.get_pm4py_version(),
            "Places": data.get_place_count(),
            "Transitions": data.get_transition_count(),
            "Arcs": data.get_arc_count(),
            "Soundness": soundness.get_status_label() if soundness else "Not evaluated",
            "Fitness (log_fitness)": metrics.format_metric("fitness") if metrics else "Not evaluated",
            "Precision": metrics.format_metric("precision") if metrics else "Not evaluated",
            "Generalization": metrics.format_metric("generalization") if metrics else "Not evaluated",
            "Simplicity": metrics.format_metric("simplicity") if metrics else "Not evaluated",
        }

        pd.DataFrame([row]).to_csv(target_path, index=False)
        return target_path
