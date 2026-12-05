# main desktop application controller window
# coordinates polymorphic BasePanel tabs, xes loading, background tasks, and status bar

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core.log_loader import EventLogLoader
from core.log_overview import LogOverviewCalculator
from ui.case_explorer_panel import CaseExplorerPanel
from ui.discovery_panel import DiscoveryPanel
from ui.overview_panel import OverviewPanel
from ui.query_panel import QueryPanel
from ui.theme import AppTheme
from ui.worker import BackgroundTaskRunner


class ProcessMiningApp:
    """main controller class for the general-purpose pm4py desktop application."""

    # constructor
    def __init__(self, root):
        # attributes
        self._root = root
        self._root.title("Process Mining Workbench — PM4Py (General-Purpose XES Analyzer & Discovery)")
        self._root.geometry("1260x820")
        self._root.minsize(1040, 680)

        AppTheme.apply(self._root)

        self._log_loader = EventLogLoader()
        self._overview_calculator = LogOverviewCalculator()
        self._task_runner = BackgroundTaskRunner(self._root)

        self._active_log = None
        self._panels = []
        self._dirty_panels = set()

        self._file_badge_var = tk.StringVar(value="Active Log: None")
        self._status_var = tk.StringVar(value="Ready. Open an XES or XES.GZ event log to start.")

        self._build_layout()

    # getters
    def get_active_log(self):
        return self._active_log

    # methods
    def _build_layout(self):
        self._root.columnconfigure(0, weight=1)
        self._root.rowconfigure(1, weight=1)

        # header bar
        header = tk.Frame(self._root, bg=AppTheme.BG_HEADER, padx=16, pady=10)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)

        title_box = tk.Frame(header, bg=AppTheme.BG_HEADER)
        title_box.grid(row=0, column=0, sticky="w")
        ttk.Label(
            title_box,
            text="Process Mining Workbench",
            style="Title.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            title_box,
            text="General-Purpose XES Analytics, Case Explorer, Process Discovery & Model Evaluation (PM4Py)",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        ttk.Label(
            header,
            textvariable=self._file_badge_var,
            style="Subtitle.TLabel",
        ).grid(row=0, column=1, sticky="e", padx=(12, 16))

        header_actions = tk.Frame(header, bg=AppTheme.BG_HEADER)
        header_actions.grid(row=0, column=2, sticky="e")

        self._open_btn = ttk.Button(
            header_actions,
            text="Import XES / .GZ...",
            style="Primary.TButton",
            command=self._prompt_open_xes,
        )
        self._open_btn.pack(side="left", padx=(0, 8))

        ttk.Button(
            header_actions,
            text="About / Versions",
            style="Secondary.TButton",
            command=self._show_about_dialog,
        ).pack(side="left")

        # main tabbed notebook (manages all BasePanel subclasses polymorphically)
        self._notebook = ttk.Notebook(self._root)
        self._notebook.grid(row=1, column=0, sticky="nsew", padx=8, pady=(8, 4))

        self._overview_panel = OverviewPanel(self._notebook, self)
        self._query_panel = QueryPanel(self._notebook, self)
        self._explorer_panel = CaseExplorerPanel(self._notebook, self)
        self._discovery_panel = DiscoveryPanel(self._notebook, self)

        self._panels = [
            self._overview_panel,
            self._query_panel,
            self._explorer_panel,
            self._discovery_panel,
        ]
        for panel in self._panels:
            self._notebook.add(panel, text=panel.get_tab_title())
        self._notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        # bottom status bar + indeterminate progress bar
        status_bar = ttk.Frame(self._root, padding=(12, 6))
        status_bar.grid(row=2, column=0, sticky="ew")
        status_bar.columnconfigure(0, weight=1)

        ttk.Label(status_bar, textvariable=self._status_var).grid(row=0, column=0, sticky="w")
        self._progress_bar = ttk.Progressbar(
            status_bar,
            mode="indeterminate",
            length=180,
        )
        self._progress_bar.grid(row=0, column=1, sticky="e", padx=(12, 0))

    def set_status(self, message):
        self._status_var.set(message)

    def set_latest_analysis_result(self, analysis_result):
        """share the most recent analysis output with the Case Explorer tab."""
        self._explorer_panel.set_analysis_context(analysis_result)

    def open_case_in_explorer(self, case_id, analysis_result=None):
        """switch to the Case Explorer tab and load a specific case trace."""
        self._flush_panel_if_dirty(self._explorer_panel)
        self._explorer_panel.inspect_case(case_id, analysis_result=analysis_result)
        self._notebook.select(self._explorer_panel)

    def _on_tab_changed(self, _event):
        if self._active_log is None or not self._dirty_panels:
            return
        selected_idx = self._notebook.index(self._notebook.select())
        if 0 <= selected_idx < len(self._panels):
            self._flush_panel_if_dirty(self._panels[selected_idx])

    def _flush_panel_if_dirty(self, panel):
        if panel in self._dirty_panels and self._active_log is not None:
            self._dirty_panels.discard(panel)
            panel.on_log_loaded(self._active_log)

    def run_background_task(self, task_function, on_success=None, on_error=None):
        """execute a blocking task in the background with busy progress indicator."""
        self._progress_bar.start(12)
        self._open_btn.configure(state="disabled")

        def handle_error(error):
            self.set_status(f"Error: {error}")
            if on_error is not None:
                on_error(error)
            else:
                messagebox.showerror("Operation Failed", str(error))

        def handle_finally():
            self._progress_bar.stop()
            self._open_btn.configure(state="normal")

        started = self._task_runner.run_task(
            task_function=task_function,
            on_success=on_success,
            on_error=handle_error,
            on_status=self.set_status,
            on_finally=handle_finally,
        )
        if not started:
            self._progress_bar.stop()
            self._open_btn.configure(state="normal")

    def _prompt_open_xes(self):
        file_path = filedialog.askopenfilename(
            title="Select an Event Log File (.xes or .xes.gz)",
            filetypes=[
                ("XES / GZ Event Logs", ("*.xes", "*.gz")),
                ("All Files", "*.*"),
            ],
        )
        if not file_path:
            return

        def task(report):
            event_log = self._log_loader.load_from_file(file_path, status_callback=report)
            report("Precomputing overview statistics and attribute summary...")
            overview_payload = (
                self._overview_calculator.build_summary(event_log),
                self._overview_calculator.build_activity_frequency_table(event_log),
                self._overview_calculator.build_attribute_info_table(event_log),
            )
            event_log.set_cached_overview(overview_payload)
            return event_log

        def on_loaded(event_log):
            self._active_log = event_log
            self._file_badge_var.set(
                f"Active Log: {event_log.get_file_name()} "
                f"({event_log.get_total_cases():,} cases, {event_log.get_total_events():,} events)"
            )
            # lazy-load hidden tabs: refresh the currently visible tab now, mark others dirty
            self._dirty_panels = set(self._panels)
            current_idx = self._notebook.index(self._notebook.select())
            if 0 <= current_idx < len(self._panels):
                self._flush_panel_if_dirty(self._panels[current_idx])

            self.set_status(
                f"Successfully loaded '{event_log.get_file_name()}' "
                f"({event_log.get_total_cases():,} cases, {event_log.get_total_events():,} events)."
            )

        self.run_background_task(task_function=task, on_success=on_loaded)

    def _show_about_dialog(self):
        env_info = self._overview_calculator.get_environment_info()
        about_message = (
            "Process Mining Workbench (PM4Py)\n"
            "General-Purpose Desktop Application — Stage 1 & Stage 2\n\n"
            "Environment Versions (Reproducibility):\n"
            f"- Python: {env_info['python_version']}\n"
            f"- PM4Py: {env_info['pm4py_version']}\n"
            f"- Pandas: {env_info['pandas_version']}\n"
            f"- Matplotlib: {env_info['matplotlib_version']}\n"
            f"- Platform: {env_info['platform']}\n\n"
            "Capabilities:\n"
            "- XES / XES.GZ import, validation, and trace sorting\n"
            "- General-purpose case query builder + FBPM Chapter 11 presets\n"
            "- Case Explorer with full ordered traces and CSV export\n"
            "- Process Discovery (Alpha Miner & Inductive Miner)\n"
            "- Petri net visualization (zoom/fit + PNG/SVG export)\n"
            "- Soundness check and Fitness, Precision, Generalization, Simplicity"
        )
        messagebox.showinfo("About Process Mining Workbench", about_message)
