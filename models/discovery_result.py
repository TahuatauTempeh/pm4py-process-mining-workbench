# encapsulated data models for process discovery, soundness, and quality metrics


class SoundnessResult:
    """stores the outcome and diagnostics of pm4py.check_soundness."""

    # constructor
    def __init__(self, status_label, is_sound=None, diagnostics=None, error_message=None):
        # attributes
        self._status_label = status_label
        self._is_sound = is_sound
        self._diagnostics = list(diagnostics) if diagnostics else []
        self._error_message = error_message

    # getters
    def get_status_label(self):
        return self._status_label

    def get_is_sound(self):
        return self._is_sound

    def get_diagnostics(self):
        return list(self._diagnostics)

    def get_error_message(self):
        return self._error_message

    # methods
    def format_diagnostics_text(self):
        if self._error_message:
            return f"Error: {self._error_message}"
        if not self._diagnostics:
            return "No additional diagnostics returned by PM4Py."
        return "\n".join(f"- {message}" for message in self._diagnostics)


class QualityMetrics:
    """stores fitness, precision, generalization, and simplicity with failure tracking."""

    # constructor
    def __init__(
        self,
        fitness=None,
        precision=None,
        generalization=None,
        simplicity=None,
        fitness_details=None,
        errors=None,
    ):
        # attributes
        self._fitness = fitness
        self._precision = precision
        self._generalization = generalization
        self._simplicity = simplicity
        self._fitness_details = dict(fitness_details) if fitness_details else {}
        self._errors = dict(errors) if errors else {}

    # getters
    def get_fitness(self):
        return self._fitness

    def get_precision(self):
        return self._precision

    def get_generalization(self):
        return self._generalization

    def get_simplicity(self):
        return self._simplicity

    def get_fitness_details(self):
        return dict(self._fitness_details)

    def get_errors(self):
        return dict(self._errors)

    # methods
    def format_metric(self, metric_key):
        """return formatted metric value or N/A with reason if computation failed."""
        value_map = {
            "fitness": self._fitness,
            "precision": self._precision,
            "generalization": self._generalization,
            "simplicity": self._simplicity,
        }
        value = value_map.get(metric_key)
        if value is None:
            reason = self._errors.get(metric_key, "Not computed")
            return f"N/A ({reason})"
        return f"{value:.4f}"


class DiscoveryResult:
    """stores a discovered petri net, markings, parameters, and timing metadata."""

    # constructor
    def __init__(
        self,
        algorithm_name,
        parameters,
        petri_net,
        initial_marking,
        final_marking,
        evaluated_cases,
        evaluated_events,
        discovery_seconds,
        pm4py_version,
        dataset_label,
    ):
        # attributes
        self._algorithm_name = algorithm_name
        self._parameters = dict(parameters) if parameters else {}
        self._petri_net = petri_net
        self._initial_marking = initial_marking
        self._final_marking = final_marking
        self._evaluated_cases = int(evaluated_cases)
        self._evaluated_events = int(evaluated_events)
        self._discovery_seconds = float(discovery_seconds)
        self._pm4py_version = pm4py_version
        self._dataset_label = dataset_label

        # evaluation results attached after evaluation runs
        self._soundness_result = None
        self._quality_metrics = None

    # getters
    def get_algorithm_name(self):
        return self._algorithm_name

    def get_parameters(self):
        return dict(self._parameters)

    def get_petri_net(self):
        return self._petri_net

    def get_initial_marking(self):
        return self._initial_marking

    def get_final_marking(self):
        return self._final_marking

    def get_evaluated_cases(self):
        return self._evaluated_cases

    def get_evaluated_events(self):
        return self._evaluated_events

    def get_discovery_seconds(self):
        return self._discovery_seconds

    def get_pm4py_version(self):
        return self._pm4py_version

    def get_dataset_label(self):
        return self._dataset_label

    def get_soundness_result(self):
        return self._soundness_result

    def get_quality_metrics(self):
        return self._quality_metrics

    def get_place_count(self):
        return len(self._petri_net.places)

    def get_transition_count(self):
        return len(self._petri_net.transitions)

    def get_arc_count(self):
        return len(self._petri_net.arcs)

    def get_visible_transition_count(self):
        return sum(1 for t in self._petri_net.transitions if t.label is not None)

    def get_silent_transition_count(self):
        return sum(1 for t in self._petri_net.transitions if t.label is None)

    # setters
    def set_soundness_result(self, soundness_result):
        self._soundness_result = soundness_result

    def set_quality_metrics(self, quality_metrics):
        self._quality_metrics = quality_metrics
