## Install DataScope on Windows 11 x64

Download **DataScope-1.0.0-Windows-x64-Setup.exe** from Assets and run it. Launch **DataScope** from the Start menu. This per-user installer includes Python and all required Python packages. You can install and run it offline.

For a portable copy, choose **DataScope-1.0.0-Windows-x64-Portable.zip**, extract the entire folder, then open **DataScope.exe**. Keep the `app` and `runtime` folders beside it. GitHub's automatic source archives are for developers.

The launcher opens your default browser on a local address. Keep the launcher open, save your work before stopping, and use **Open workspace** to reopen a closed tab. Start with the included retail sample or choose **Project History → New project**.

### What's included

- Import CSV, Excel, JSON and Parquet files. Explore, clean and undo edits.
- Inspect quality and statistics, build interactive charts and dashboards, and export reports.
- Work locally without an account. Projects remain in `%LOCALAPPDATA%\DataScope` after uninstall.

### Before installing

The launcher and setup are unsigned. Windows may show an unknown publisher warning. Download from this repository and compare the file hash against **SHA256SUMS.txt**. In PowerShell, run `Get-FileHash .\DataScope-1.0.0-Windows-x64-Setup.exe -Algorithm SHA256` from your download folder.

PDF or Excel reports with chart images require Chrome or a compatible Chromium browser on the machine. HTML reports embed interactive charts offline.

[Usage guide and limits](https://github.com/Anomerus/DataScope/blob/v1.0.0/README.md) · [Report a problem](https://github.com/Anomerus/DataScope/issues)
