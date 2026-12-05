# Process Mining Workbench (PM4Py Desktop Application)

A general-purpose desktop process mining application built with **Python**, **PM4Py**, and **Tkinter**, designed cleanly with **Object-Oriented Programming (OOP)** principles. It supports both **Stage 1 (Event Log Analytics & FBPM Chapter 11 Exercises on BPIC17)** and **Stage 2 (Process Discovery & Model Quality Evaluation on Sepsis Cases / Exercise 11.10)**, as well as any other valid `.xes` or `.xes.gz` event log.

---

## Architecture & OOP Design

The codebase is split into clean, single-responsibility modules demonstrating all four OOP pillars:

- **Encapsulation (`models/`)**:
  - `EventLogData` encapsulates the loaded DataFrame, schema column mapping, metadata, and cached full-trace case durations (so event-level filtering never distorts cycle times).
  - `AnalysisResult`, `DiscoveryResult`, `SoundnessResult`, and `QualityMetrics` expose clean getters/setters and formatting helpers.
- **Abstraction (`ABC` + `@abstractmethod`)**:
  - `BaseCaseAnalyzer` (`core/analyzers/base_analyzer.py`) defines the shared template workflow for every case-level query.
  - `BaseProcessMiner` (`core/discovery/base_miner.py`) defines the shared discovery & timing contract.
  - `BasePetriNetRenderer` (`core/discovery/petri_net_renderer.py`) defines Petri net rendering to PNG/SVG.
  - `BaseExporter` (`core/exporter.py`) defines CSV export behavior.
  - `BasePanel` (`ui/base_panel.py`) defines the tab panel interface (`get_tab_title`, `on_log_loaded`, `reset_view`).
- **Inheritance**:
  - `AllCasesAnalyzer`, `ContainsActivityAnalyzer`, `EndpointActivityAnalyzer`, `RepeatedActivityAnalyzer`, and `EventuallyFollowsAnalyzer` inherit from `BaseCaseAnalyzer`.
  - `SameResourceAnalyzer` inherits from `RepeatedActivityAnalyzer` (multilevel inheritance), reusing `_select_target_events()` before applying same-resource grouping and empty-resource exclusion.
  - `AlphaProcessMiner` and `InductiveProcessMiner` inherit from `BaseProcessMiner`.
  - `GraphvizPetriNetRenderer` and `MatplotlibPetriNetRenderer` inherit from `BasePetriNetRenderer`.
  - `OverviewPanel`, `QueryPanel`, `CaseExplorerPanel`, and `DiscoveryPanel` inherit from `BasePanel`.
- **Polymorphism**:
  - `QueryPanel` executes any analyzer through `analyzer.run(event_log)` and renders any `AnalysisResult` uniformly.
  - `DiscoveryPanel` runs any miner through `miner.discover(event_log)` and renders through `renderer.render_to_file(...)` (automatically using PM4Py Graphviz when `dot` is installed or falling back cleanly to the built-in Matplotlib renderer).
  - `ProcessMiningApp` updates every tab via `panel.on_log_loaded(event_log)` over a list of `BasePanel` objects.

---

## Project Structure

```text
Data Mining Kelompok/
├── main.py                              # Application entrypoint
├── requirements.txt                     # Python dependencies
├── README.md                            # Project documentation
├── models/                              # Encapsulated data models
│   ├── event_log_data.py
│   ├── analysis_result.py
│   └── discovery_result.py
├── core/                                # Business logic & PM4Py services
│   ├── log_loader.py                    # F01 / F08 XES & XES.GZ loader + validator
│   ├── log_overview.py                  # F02 Overview stats, frequencies, env versions
│   ├── case_explorer.py                 # F07 Case search & ordered trace viewer
│   ├── exporter.py                      # CSV exporters (summary, cases, discovery metrics)
│   ├── analyzers/                       # F03-F06 General-purpose polymorphic analyzers
│   │   ├── base_analyzer.py
│   │   ├── all_cases_analyzer.py
│   │   ├── contains_activity_analyzer.py
│   │   ├── endpoint_activity_analyzer.py
│   │   ├── repeated_activity_analyzer.py
│   │   ├── same_resource_analyzer.py
│   │   ├── eventually_follows_analyzer.py
│   │   └── preset_factory.py            # Optional one-click FBPM Ch.11 presets
│   └── discovery/                       # F09-F12 Process discovery, evaluation & rendering
│       ├── base_miner.py
│       ├── alpha_miner.py
│       ├── inductive_miner.py
│       ├── model_evaluator.py
│       └── petri_net_renderer.py
├── ui/                                  # Modular Tkinter GUI
│   ├── theme.py
│   ├── worker.py                        # Background thread runner (non-blocking UI)
│   ├── base_panel.py
│   ├── overview_panel.py
│   ├── query_panel.py
│   ├── case_explorer_panel.py
│   ├── discovery_panel.py
│   └── main_window.py
└── tests/                               # Synthetic XES unit test suite (pytest)
    ├── synthetic_log_builder.py
    ├── test_log_loader_and_overview.py
    ├── test_analyzers.py
    └── test_discovery_and_evaluation.py
```

---

## Installation & Running

1. Install Python 3.10+ (with built-in Tkinter).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(Optional: install system Graphviz so `dot` is on `PATH` if you prefer PM4Py's native Graphviz layout; otherwise the built-in Matplotlib Petri net renderer works automatically with zero extra setup.)*
3. Launch the desktop app:
   ```bash
   python3 main.py
   ```
4. Run the unit tests:
   ```bash
   pytest -v
   ```

---

## Using the Application

1. **Open XES File:** Click **Open XES File...** in the top header and pick any `.xes` or `.xes.gz` event log (e.g., **BPIC17** or **Sepsis Cases**).
2. **Tab 1 — Overview & Log Status:** View total cases, total events, unique activities, cycle time stats, detected attributes (`lifecycle:transition`, `org:resource`), activity frequencies, and searchable case durations.
3. **Tab 2 — Case Query & Analysis:**
   - Build custom queries on **any dataset** by picking a Rule Type and choosing activities/lifecycles dynamically populated from the loaded log.
   - Or use the **FBPM Ch. 11 Preset** dropdown / **Run Full Ch. 11 Suite** button on BPIC17 to answer Exercises `11.7 A–E`, `11.15`, `11.18`, and `11.22` dynamically, inspect case evidence, and export CSVs.
4. **Tab 3 — Case Explorer:** Search any case ID (across the full log or the latest analysis) to inspect its ordered trace, cycle time, and highlighted matching evidence.
5. **Tab 4 — Process Discovery & Evaluation:**
   - Select **Alpha Miner** (default) or **Inductive Miner** (`noise_threshold = 0.0` baseline), choose full log or a labeled case subset, and click **1. Run Discovery**.
   - Zoom/pan/fit the rendered Petri net and export it as **PNG** or **SVG**.
   - Click **2. Evaluate Soundness & Quality** to run `pm4py.check_soundness`, `fitness_token_based_replay` (`log_fitness`), `precision_token_based_replay`, `generalization_tbr`, and `simplicity_petri_net`.
