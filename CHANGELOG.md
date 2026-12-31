# Changelog

## 1.2.0

- Desktop-only workspace with per-launch access checks, remembered window placement and Save, Discard or Cancel on close.
- Light, dark and Windows appearance, a compact sidebar and quick actions with Ctrl+K.
- Inspect missing values and duplicate rows from Overview. Save Explorer views and export matching or selected rows.
- Search, sort and filter projects. Recover the previous five saves and transfer projects in .datascope files.
- Keep saved chart, analysis, dashboard and view references aligned with column renames, undo and redo.
- Check for newer releases manually in Settings.

## 1.1.0

- DataScope now opens in a resizable Windows desktop window with an embedded WebView2 workspace.
- Starting the app again restores the existing window. Closing the window stops the local service and prompts if changes may be unsaved.
- The installer keeps the same application ID, project library and settings as 1.0.0. The portable and source builds use the same window.
- Release tests exercise the actual desktop executable, including imports, PDF download, project reload and shutdown.

## 1.0.0

### Added

- Windows 11 x64 per-user installer and portable ZIP with a private Python runtime, a desktop launcher, a free loopback port and checksums.

- Windows launcher, dark Streamlit interface, searchable navigation, keyboard shortcuts and persisted preferences.
- Local CSV, XLS, XLSX, JSON and Parquet imports with validation, sheet selection and previews.
- Quality overview, rule-based insights, paginated exploration, column inspection and reviewed data transformations with replayable history.
- Descriptive statistics, correlation matrices, three outlier detectors and 15 Plotly chart types.
- Dashboards with shared filters and five widget types.
- SQLite project library with versioned JSON manifests, compressed Arrow tables, autosave and concurrent edit detection.
- Configurable PDF, Excel, HTML and JSON reports plus working-table CSV export.
- Synthetic examples, pytest suite, Windows CI workflow and an optional offline browser test.
