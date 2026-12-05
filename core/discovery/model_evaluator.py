# evaluates correctness (soundness) and the four quality dimensions via pm4py built-ins

import warnings

from models.discovery_result import QualityMetrics, SoundnessResult


class PetriNetEvaluator:
    """runs pm4py soundness and quality metric evaluations on a discovered petri net."""

    # methods
    def check_soundness(self, discovery_result, status_callback=None):
        """run pm4py.check_soundness and safely unpack boolean status and diagnostics."""
        import pm4py

        self._report(status_callback, "Checking Petri net soundness with PM4Py...")
        petri_net = discovery_result.get_petri_net()
        initial_marking = discovery_result.get_initial_marking()
        final_marking = discovery_result.get_final_marking()

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                raw_result = pm4py.check_soundness(
                    petri_net,
                    initial_marking,
                    final_marking,
                )

            # some pm4py versions return (bool, diagnostics_dict); unpack carefully
            if isinstance(raw_result, tuple):
                is_sound = bool(raw_result[0])
                diagnostics_dict = raw_result[1] if len(raw_result) > 1 else {}
            else:
                is_sound = bool(raw_result)
                diagnostics_dict = {}

            diagnostics_list = self._extract_diagnostics(diagnostics_dict)
            status_label = "Sound" if is_sound else "Not Sound"

            soundness_result = SoundnessResult(
                status_label=status_label,
                is_sound=is_sound,
                diagnostics=diagnostics_list,
            )
        except Exception as error:
            soundness_result = SoundnessResult(
                status_label="N/A",
                is_sound=None,
                diagnostics=[],
                error_message=str(error),
            )

        discovery_result.set_soundness_result(soundness_result)
        return soundness_result

    def evaluate_quality(self, event_log, discovery_result, status_callback=None):
        """compute fitness, precision, generalization, and simplicity with pm4py defaults."""
        import pm4py

        dataframe = event_log.get_dataframe()
        case_column = event_log.get_case_column()
        activity_column = event_log.get_activity_column()
        timestamp_column = event_log.get_timestamp_column()

        petri_net = discovery_result.get_petri_net()
        initial_marking = discovery_result.get_initial_marking()
        final_marking = discovery_result.get_final_marking()

        fitness_value = None
        fitness_details = {}
        precision_value = None
        generalization_value = None
        simplicity_value = None
        errors = {}

        # 1. fitness (token-based replay -> log_fitness)
        self._report(status_callback, "Evaluating fitness (token-based replay)...")
        try:
            fitness_output = pm4py.fitness_token_based_replay(
                dataframe,
                petri_net,
                initial_marking,
                final_marking,
                activity_key=activity_column,
                timestamp_key=timestamp_column,
                case_id_key=case_column,
            )
            if isinstance(fitness_output, dict) and "log_fitness" in fitness_output:
                fitness_value = float(fitness_output["log_fitness"])
                fitness_details = dict(fitness_output)
            else:
                fitness_value = float(fitness_output)
        except Exception as error:
            errors["fitness"] = str(error)

        # 2. precision (token-based replay)
        self._report(status_callback, "Evaluating precision (token-based replay)...")
        try:
            precision_output = pm4py.precision_token_based_replay(
                dataframe,
                petri_net,
                initial_marking,
                final_marking,
                activity_key=activity_column,
                timestamp_key=timestamp_column,
                case_id_key=case_column,
            )
            precision_value = float(precision_output)
        except Exception as error:
            errors["precision"] = str(error)

        # 3. generalization (tbr)
        self._report(status_callback, "Evaluating generalization (TBR)...")
        try:
            generalization_output = pm4py.generalization_tbr(
                dataframe,
                petri_net,
                initial_marking,
                final_marking,
                activity_key=activity_column,
                timestamp_key=timestamp_column,
                case_id_key=case_column,
            )
            generalization_value = float(generalization_output)
        except Exception as error:
            errors["generalization"] = str(error)

        # 4. simplicity
        self._report(status_callback, "Evaluating simplicity...")
        try:
            simplicity_output = pm4py.simplicity_petri_net(
                petri_net,
                initial_marking,
                final_marking,
            )
            simplicity_value = float(simplicity_output)
        except Exception as error:
            errors["simplicity"] = str(error)

        quality_metrics = QualityMetrics(
            fitness=fitness_value,
            precision=precision_value,
            generalization=generalization_value,
            simplicity=simplicity_value,
            fitness_details=fitness_details,
            errors=errors,
        )
        discovery_result.set_quality_metrics(quality_metrics)
        return quality_metrics

    @staticmethod
    def _extract_diagnostics(diagnostics_dict):
        """pull readable diagnostic strings from pm4py's soundness diagnostics dictionary."""
        if not isinstance(diagnostics_dict, dict):
            return []

        messages = []
        for key, value in diagnostics_dict.items():
            key_name = getattr(key, "value", str(key))
            if key_name == "diagnostic_messages" and isinstance(value, (list, tuple)):
                for item in value:
                    messages.append(str(item))
            elif key_name == "dead_tasks" and value:
                dead_names = [str(task) for task in value]
                messages.append(f"Dead tasks ({len(dead_names)}): {', '.join(dead_names[:8])}")
            elif key_name == "uncovered_places_s_component" and value:
                uncovered = [str(place) for place in value]
                messages.append(
                    f"Uncovered places ({len(uncovered)}): {', '.join(uncovered[:8])}"
                )

        return messages

    @staticmethod
    def _report(status_callback, message):
        if status_callback is not None:
            status_callback(message)
