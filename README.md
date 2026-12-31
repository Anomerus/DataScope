# DataScope

A local analytics workspace for Windows 11. Open a file, check its quality, preview edits, compare fields and turn the results into interactive charts or a report. DataScope opens in a dedicated, resizable Windows window. Python, the project library and all calculations run on your computer.

## Windows 11 x64 · 1.2.0

**[Download the Windows installer](https://github.com/Anomerus/DataScope/releases/download/v1.2.0/DataScope-1.2.0-Windows-x64-Setup.exe)** · [Portable ZIP](https://github.com/Anomerus/DataScope/releases/download/v1.2.0/DataScope-1.2.0-Windows-x64-Portable.zip) · [SHA-256 checksums](https://github.com/Anomerus/DataScope/releases/download/v1.2.0/SHA256SUMS.txt) · [Release notes](https://github.com/Anomerus/DataScope/releases/tag/v1.2.0)

The installer includes Python and all Python packages. You can install offline without administrator rights. Start **DataScope** from the Start menu. For the portable edition, extract the entire ZIP and run **DataScope.exe** in the extracted folder.

DataScope displays the workspace in its own window. Launch it again to bring that window forward. Closing the window stops the private local server. When prompted, choose **Save**, **Discard** or **Cancel**. Window size and position are remembered.

**Upgrading from 1.0.0?** Save your work, choose **Stop** in the old launcher and run the new installer. Your local projects and preferences stay in the same folder. Windows 11 normally includes the [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). If the runtime is missing, install the Evergreen Runtime and reopen DataScope. For startup diagnostics check `%LOCALAPPDATA%\DataScope\launcher.log`.

The installer and launcher are unsigned. Windows may show an unknown publisher warning. Compare your download with the release's `SHA256SUMS.txt` using PowerShell's `Get-FileHash`. To uninstall, use **Settings → Apps → Installed apps**. Your project library stays in place. The portable edition uses the same library.

For PDF and Excel reports containing chart images, install Chrome or a compatible Chromium browser. Interactive HTML reports work offline without this extra renderer.

## Working faster

- Choose **Dark**, **Light**, or **Windows** under Settings. Choose **Check for updates** to check the latest stable GitHub release manually.
- Click **Missing values** or **Duplicate rows** on Overview to inspect affected records. Duplicate rows exclude the first occurrence.
- In Data Explorer, use **Saved views** to store search, filters, sorting and visible columns for the current dataset. Export all matching rows across pages or select rows on the current page and export those. Both CSV options respect visible column order.
- In Project History, search by name, sort or show favorites. **Transfer a project** creates a .datascope file containing original data, operations, views, settings, charts and dashboards. Importing opens a new copy. Only open trusted files. Limits are 64 MiB per archive, 4 MiB of metadata and 256 MiB of expanded Parquet data.
- **Recovery snapshots** keeps up to five previous saves in the same library. Restoring opens a separate copy. Deleting the project also deletes its snapshots. Keep independent backups for disk loss.

## Screenshots

![Dataset overview showing row counts, data types, missing values and sample orders](docs/overview.png)

![Chart editor showing revenue by region, including orders without a region](docs/charts.png)

Both screenshots use the bundled synthetic retail dataset.

## Run from source on Windows 11

Use 64-bit Python 3.12 and the WebView2 Runtime. Open PowerShell in this repository. A first installation needs access to a package index or an offline wheel directory.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Double-click **Start DataScope.bat**. It builds the desktop shell using the Windows .NET Framework compiler and downloads a hash-checked WebView2 SDK from NuGet on first use. The installer above already includes the compiled shell.

The launcher is the only supported entry point. It passes a per-launch secret over a private pipe to the UI service. Only the desktop view has the matching session cookie. The workspace rejects standalone clients. Exported HTML files contain report content and do not open the app.

PDF and Excel reports containing charts require a locally installed Chrome or compatible Chromium executable for Kaleido. For a nonstandard installation, set `$env:BROWSER_PATH` to the executable before starting. HTML embeds Plotly and works offline without Kaleido. Reports without charts also work without that renderer.

## First project

1. **Start fresh.** The first launch opens a synthetic sample. Use **Project History → New project** for an empty workspace. Importing directly from the sample adds your file to the same project.
2. **Import.** Drop a CSV, XLSX, XLS, JSON or Parquet file into **Import data**. Check headings, row counts, types and warning messages. Select the worksheet, encoding, number separators, missing markers or date columns as needed. For IDs with leading zeroes, choose **Read as text** before import. Switch datasets in the page header.
3. **Explore.** Review missing cells, duplicates and automatic insights. In **Data Explorer**, search across columns or combine up to five filters. The Sort by control sorts the full result. The grid header sorts the displayed page. Drag column boundaries to resize. Select rows to inspect them together.
4. **Clean.** In **Data Cleaning**, select an operation. Preview the changes, then confirm. You can fill missing values, deduplicate on selected keys, standardize text, convert types, reorder fields, split and combine columns, filter rows or calculate new values. The column inspector offers the same review process for renames and conversions.
5. **Analyze.** Compare numerical summaries, category frequencies and date counts. Choose Pearson or Spearman for paired numeric fields. Review IQR, Z-score or modified Z-score flags in context. Download flagged records separately. **Save analysis settings** retains the last selected analysis per dataset.
6. **Visualize.** Choose axes, aggregation, sorting, filters, grouping and colors. Chart types include vertical, horizontal and stacked bars, lines, areas, time series, pies, donuts, scatter, bubbles, histograms, boxes, violins, heatmaps and correlation matrices. Hover over the chart for PNG export or download an interactive HTML file.
7. **Build a dashboard.** Save a chart first. Create a dashboard, add widgets, reorder them under **Edit widget** and set the column count under **Manage dashboard**. Shared filters apply to every widget. A dashboard stores a copy of each chart configuration and recomputes values from the current table. Removing a library chart keeps dashboard copies intact.
8. **Save.** The first save creates a named entry in the local library. Autosave applies subsequent changes to saved projects by default. Change this in **Settings**. Use **Save as** to switch to a new copy. **Duplicate project** copies the last saved state and leaves your current workspace open. A star pins a project near the top of the library.
9. **Export.** Select report sections, chart and widget selections in **Reports**. Review the preview and generate the file. PDF and HTML present the selected sections. Excel optionally includes a working data sheet. JSON contains report content and saved analysis settings. CSV contains the working dataset. Report filenames include a timestamp. WebView2 handles downloads inside the desktop app.

### Shortcuts

| Action | Keys |
| --- | --- |
| Quick actions | Ctrl+K |
| Import | Ctrl+O |
| Save project | Ctrl+S |
| Undo / redo in Data Cleaning | Ctrl+Z / Ctrl+Y |

Your keyboard layout may reserve a key combination. Each action also has a visible button.

### Example files

- [Retail orders.csv](sample_data/Retail%20orders.csv) has 12,480 synthetic rows, 80 duplicate rows and 1,757 missing cells. The sample opens with Order date parsed. Use the same setting when importing manually. Rebuild the file with `python sample_data/generate.py`.
- [contacts.json](sample_data/contacts.json) contains three fictional records. Removing exact duplicates should leave two rows. Try trimming names and standardizing city casing.
- [legacy.xls](sample_data/legacy.xls) is a tiny synthetic workbook for checking the legacy reader.

## How to interpret the results

The health score is a heuristic. It gives 70% weight to the fraction of populated cells and 30% to the fraction of rows retained after removing exact duplicates, scaled to 100. Empty tables receive no score. Valid repeated events can lower the score. Fully populated but inaccurate data may score highly.

Statistics exclude missing values except where indicated. Standard deviation and variance use the sample convention. A tied mode shows the smallest repeated value. IQR fences extend beyond Q1 and Q3 by a multiple of their difference. Z-scores use population standard deviation. Modified Z-scores use the median absolute deviation and can be undefined when that spread is zero.

Correlations need three paired values and variation in both fields. Correlation does not establish causation. The insight engine checks missing cells and repeated rows across the full table. Broader rules examine the first 12 fields of each type and the first date. Strong associations require at least ten paired values and an absolute correlation of at least 0.8. Monthly patterns describe monotonic changes over four or more observed months. No model or external AI service is involved.

## Storage and privacy

- The default configuration binds to the loopback address, disables Streamlit usage statistics and keeps CORS and XSRF protections enabled. Use this single-user application on a trusted local machine. Do not expose it through a network proxy or public tunnel.
- Projects live in `%LOCALAPPDATA%\DataScope\library.sqlite3`. Set `DATASCOPE_HOME` before launch to choose a different directory. Diagnostics rotate in the same folder and record failure types and code locations. The library is unencrypted. Use operating system access controls and keep backups private.
- To back up, close DataScope and copy the entire storage directory. To restore, close DataScope, keep the old directory as a backup and point `DATASCOPE_HOME` at the restored copy.
- Project format 1 uses a JSON manifest and compressed Arrow IPC tables inside SQLite transactions. It embeds the original **parsed table** and changed working copy. Moving the source file requires no relinking. Keep original files separately for workbook formatting, macros, formula definitions or unimported sheets.
- Changes are replayed from the original table for undo and redo. An edit after undo replaces later steps. Restore original is itself undoable. Concurrent changes trigger a revision conflict. Use Save as to preserve a separate copy. Snapshots share the original tables in the library and replay saved edits.
- Imports never evaluate formulas or run user expressions. CSV and XLSX exports prefix formula-like text with an apostrophe. This changes those text values intentionally. Reports, especially interactive HTML and JSON, can include underlying chart data. Review before sharing.

## Architecture

| Location | Responsibility |
| --- | --- |
| `app.py`, `ui/`, `assets/` | Streamlit shell, navigation, dialogs, review controls and nine workspace pages |
| `config/`, `.streamlit/` | Pydantic preferences and loopback server configuration |
| `core/` | Ingestion, validation, filtering, revision-scoped caches, diagnostics and project serialization |
| `cleaning/` | Explicit Pandas transformations and deterministic history replay |
| `analytics/` | NumPy, Pandas and SciPy calculations, quality profile and evidence-based rules |
| `visualization/` | Plotly chart specifications and dashboard computation |
| `database/` | SQLite schema, transactions, favorites and preferences |
| `export/` | Shared report content, ReportLab PDF, OpenPyXL, Plotly HTML, JSON and CSV |
| `windows/` | WinForms and WebView2 desktop host, Windows packaging and desktop integration tests |
| `tests/` | Unit, integration, Streamlit and browser checks |

See the [phase record](docs/PHASES.md) for implementation and verification details.

## Limits

| Resource | Current limit |
| --- | --- |
| Input | 64 MiB per file, 256 MiB expanded XLSX or Parquet metadata estimate |
| Parsed table | 500,000 rows, 500 columns, 8 million cells and 256 MiB of estimated Pandas memory |
| Explorer | 10–500 rows per page |
| Charts | 50,000 plotted records after aggregation, 60 color groups or pie slices, 10,000 heatmap cells |
| Correlation workspace | 30 fields at once |
| Raw Excel data sheet | 500,000 cells. Use CSV for larger tables |

Memory peaks can exceed the parsed size during decoding, preview, export and history replay. Projects load all datasets into memory. Split wide or large files first. Large previews have progress and cancellation checkpoints. A running native parser or renderer may need to finish before the interface responds.

JSON must be a flat array of records. Nested and binary columns require preprocessing. Header detection is a guess. Excel readers use cached results, so formula cells without a stored value may be blank. Automatic date interpretation can be ambiguous. Use explicit conversion formats for those fields. Text casing and numeric conversion can change identifiers.

Renaming updates linked fields automatically. Removing fields may require rebuilding linked charts, analyses, saved views or dashboards. The report preview limits itself to 25 blocks and 10 sample rows per table. PDF glyph coverage depends on local fonts. Use HTML for complex typography.

## Development and verification

Run these commands from the repository root after installing the requirements. Pytest uses a temporary library. The chart image test skips when it cannot locate a supported browser.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip install ruff playwright
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

See the [desktop verification instructions](windows/README.md) to test packaged apps using a temporary project library.

## Windows packaging

The [packaging guide](windows/README.md) covers rebuilding and verifying the installer and portable ZIP. The [release workflow](.github/workflows/release.yml) tests the downloadable files before publishing them.

## Roadmap

- Add chunked processing for larger files.
- Expand report typography and accessibility testing.

## License

[MIT](LICENSE). See the [changelog](CHANGELOG.md) for the current release scope.
