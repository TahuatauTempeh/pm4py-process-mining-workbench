# overview panel (F01, F02, F08): displays log status, summary metrics,
# activity frequencies, paginated searchable case durations, and attribute validation

import tkinter as tk
from tkinter import ttk

from core.case_explorer import CaseExplorerService
from core.log_overview import LogOverviewCalculator
from ui.base_panel import BasePanel


class OverviewPanel(BasePanel):
    """shows imported xes summary metrics, attributes, activities, and case durations."""

    _PAGE_SIZE = 200

    # constructor
    def __init__(self, parent, app_controller):
        # attributes
        self._overview_calculator = LogOverviewCalculator()
        self._case_explorer_service = CaseExplorerService()
        self._filtered_cases_df = None
        self._case_page = 0
        self._case_total_pages = 1

        self._total_cases_var = tk.StringVar(value="-")
        self._total_events_var = tk.StringVar(value="-")
        self._unique_activities_var = tk.StringVar(value="-")
        self._mean_cycle_var = tk.StringVar(value="-")
        self._median_cycle_var = tk.StringVar(value="-")
        self._meta_info_var = tk.StringVar(
            value="No event log loaded. Click 'Import XES / .GZ...' in the header to begin."
        )
        self._case_search_var = tk.StringVar(value="")
        self._case_count_hint_var = tk.StringVar(value="")

        super().__init__(parent, app_controller)

    # getters
    def get_tab_title(self):
        return "1. Overview & Log Status"

    # methods
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # kpi cards row
        kpi_row = ttk.Frame(self, padding=(12, 10, 12, 6))
        kpi_row.grid(row=0, column=0, sticky="ew")
        for col_index in range(5):
            kpi_row.columnconfigure(col_index, weight=1)

        cards = [
            ("Total Cases", self._total_cases_var),
            ("Total Events", self._total_events_var),
            ("Unique Activities", self._unique_activities_var),
            ("Mean Cycle Time (days)", self._mean_cycle_var),
            ("Median Cycle Time (days)", self._median_cycle_var),
        ]
        for col_index, (title, variable) in enumerate(cards):
            card = self.create_kpi_card(kpi_row, title, variable)
            card.grid(row=0, column=col_index, sticky="nsew", padx=(0 if col_index == 0 else 8, 0))

        # dataset metadata & schema validation strip
        meta_frame = ttk.Labelframe(
            self,
            text="Dataset Status & Attribute Mapping",
            style="Card.TLabelframe",
            padding=(12, 8),
        )
        meta_frame.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 8))
        ttk.Label(
            meta_frame,
            textvariable=self._meta_info_var,
            style="CardText.TLabel",
            justify="left",
            wraplength=1120,
        ).pack(anchor="w")

        # detail tables notebook
        sub_notebook = ttk.Notebook(self)
        sub_notebook.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))

        # sub-tab 1: activity frequencies
        activity_tab = ttk.Frame(sub_notebook, padding=8)
        activity_tab.rowconfigure(0, weight=1)
        activity_tab.columnconfigure(0, weight=1)
        activity_container, self._activity_tree = self.create_scrollable_treeview(
            activity_tab,
            columns=("activity", "event_count", "case_count", "event_share_pct", "case_coverage_pct"),
            headings=("Activity Name", "Event Count", "Unique Cases", "Event Share (%)", "Case Coverage (%)"),
            column_widths=(360, 120, 120, 140, 150),
        )
        activity_container.grid(row=0, column=0, sticky="nsew")
        sub_notebook.add(activity_tab, text="Activity Frequencies")

        # sub-tab 2: paginated case durations with live search
        case_tab = ttk.Frame(sub_notebook, padding=8)
        case_tab.rowconfigure(1, weight=1)
        case_tab.columnconfigure(0, weight=1)

        search_bar = ttk.Frame(case_tab)
        search_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(search_bar, text="Search Case ID:").pack(side="left", padx=(0, 6))
        search_entry = ttk.Entry(search_bar, textvariable=self._case_search_var, width=28)
        search_entry.pack(side="left", padx=(0, 6))
        search_entry.bind("<Return>", lambda _event: self._apply_case_search())
        ttk.Button(
            search_bar,
            text="Filter",
            style="Secondary.TButton",
            command=self._apply_case_search,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            search_bar,
            text="Inspect Selected Case",
            style="Primary.TButton",
            command=self._inspect_selected_case,
        ).pack(side="left", padx=(0, 10))

        # pagination buttons on right
        ttk.Button(
            search_bar,
            text="Next >",
            style="Secondary.TButton",
            command=lambda: self._change_case_page(1),
        ).pack(side="right")
        ttk.Button(
            search_bar,
            text="< Prev",
            style="Secondary.TButton",
            command=lambda: self._change_case_page(-1),
        ).pack(side="right", padx=(0, 4))
        ttk.Label(search_bar, textvariable=self._case_count_hint_var).pack(side="right", padx=(0, 10))

        case_container, self._case_tree = self.create_scrollable_treeview(
            case_tab,
            columns=("case_id", "event_count", "duration_days", "start_time", "end_time"),
            headings=("Case ID", "Events", "Cycle Time (days)", "Start Timestamp", "End Timestamp"),
            column_widths=(190, 90, 140, 240, 240),
        )
        case_container.grid(row=1, column=0, sticky="nsew")
        self._case_tree.bind("<Double-1>", lambda _event: self._inspect_selected_case())
        sub_notebook.add(case_tab, text="Case Durations")

        # sub-tab 3: available attributes
        attr_tab = ttk.Frame(sub_notebook, padding=8)
        attr_tab.rowconfigure(0, weight=1)
        attr_tab.columnconfigure(0, weight=1)
        attr_container, self._attr_tree = self.create_scrollable_treeview(
            attr_tab,
            columns=("attribute", "dtype", "non_null_count", "missing_pct", "unique_values"),
            headings=("Attribute Column", "Data Type", "Non-Null Rows", "Missing (%)", "Unique Values"),
            column_widths=(280, 180, 130, 120, 130),
        )
        attr_container.grid(row=0, column=0, sticky="nsew")
        sub_notebook.add(attr_tab, text="Available Attributes")

    def on_log_loaded(self, event_log):
        self._event_log = event_log
        self._case_search_var.set("")
        self._case_page = 0

        # use background-precomputed overview payload when available so UI stays instant
        cached = event_log.get_cached_overview()
        if cached is not None:
            summary, activity_df, attribute_df = cached
        else:
            summary = self._overview_calculator.build_summary(event_log)
            activity_df = self._overview_calculator.build_activity_frequency_table(event_log)
            attribute_df = self._overview_calculator.build_attribute_info_table(event_log)

        self._total_cases_var.set(f"{summary['total_cases']:,}")
        self._total_events_var.set(f"{summary['total_events']:,}")
        self._unique_activities_var.set(f"{summary['unique_activities']:,}")
        self._mean_cycle_var.set(f"{summary['mean_cycle_time_days']:.4f}")
        self._median_cycle_var.set(f"{summary['median_cycle_time_days']:.4f}")

        lifecycle_status = (
            f"Detected ({summary['lifecycle_column']})"
            if summary["has_lifecycle"]
            else "Not present"
        )
        resource_status = (
            f"Detected ({summary['resource_column']})"
            if summary["has_resource"]
            else "Not present"
        )
        self._meta_info_var.set(
            f"File: {summary['file_name']}   |   "
            f"Time Range: {summary['start_timestamp']}  ->  {summary['end_timestamp']}\n"
            f"Mapping: case='{summary['case_column']}', activity='{summary['activity_column']}', "
            f"timestamp='{summary['timestamp_column']}'   |   "
            f"Lifecycle: {lifecycle_status}   |   Resource: {resource_status}   |   "
            f"Min/Max Cycle Time: {summary['min_cycle_time_days']:.4f} / {summary['max_cycle_time_days']:.4f} days   |   "
            f"Dropped Invalid Rows: {summary['dropped_rows']:,}"
        )

        self.populate_treeview(
            self._activity_tree,
            activity_df,
            ["activity", "event_count", "case_count", "event_share_pct", "case_coverage_pct"],
            max_rows=500,
            formatters={
                "event_count": lambda value: f"{int(value):,}",
                "case_count": lambda value: f"{int(value):,}",
                "event_share_pct": lambda value: f"{float(value):.2f}%",
                "case_coverage_pct": lambda value: f"{float(value):.2f}%",
            },
        )
        self.populate_treeview(
            self._attr_tree,
            attribute_df,
            ["attribute", "dtype", "non_null_count", "missing_pct", "unique_values"],
            max_rows=300,
            formatters={
                "non_null_count": lambda value: f"{int(value):,}",
                "missing_pct": lambda value: f"{float(value):.2f}%",
                "unique_values": lambda value: f"{int(value):,}",
            },
        )
        self._apply_case_search()

    def reset_view(self):
        self._case_search_var.set("")
        self._case_page = 0
        if self._event_log is not None:
            self._apply_case_search()

    def _apply_case_search(self):
        if self._event_log is None:
            return

        self._case_page = 0
        self._filtered_cases_df = self._case_explorer_service.filter_cases_by_query(
            self._event_log.get_case_durations_ref(),
            self._case_search_var.get(),
        )
        self._render_case_page()

    def _change_case_page(self, delta):
        if self._filtered_cases_df is None or self._filtered_cases_df.empty:
            return
        new_page = max(0, min(self._case_total_pages - 1, self._case_page + delta))
        if new_page != self._case_page:
            self._case_page = new_page
            self._render_case_page()

    def _render_case_page(self):
        page, total_pages, start_row, end_row, total = self.populate_treeview_page(
            self._case_tree,
            self._filtered_cases_df,
            ["case_id", "event_count", "duration_days", "start_time", "end_time"],
            page_index=self._case_page,
            page_size=self._PAGE_SIZE,
            formatters={
                "event_count": lambda value: f"{int(value):,}",
                "duration_days": lambda value: f"{float(value):.4f}",
            },
        )
        self._case_page = page
        self._case_total_pages = total_pages
        if total == 0:
            self._case_count_hint_var.set("0 matching cases")
        else:
            self._case_count_hint_var.set(
                f"Page {page + 1}/{total_pages} ({start_row:,}-{end_row:,} of {total:,})"
            )

    def _inspect_selected_case(self):
        selected_items = self._case_tree.selection()
        if not selected_items:
            return
        values = self._case_tree.item(selected_items[0], "values")
        if values:
            self._app.open_case_in_explorer(str(values[0]), analysis_result=None)
