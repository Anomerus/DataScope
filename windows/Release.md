## DataScope now opens in its own desktop window

Launch **DataScope** from the Start menu. Your workspace opens directly in a resizable Windows window without launching your default browser. A second launch brings the existing window forward. Closing the window stops the local service. If a warning appears, choose **No** to go back and save your work.

### Install or update

1. **Upgrading from 1.0.0** — Save your work and click **Stop** in the old launcher.
2. Download **DataScope-1.1.0-Windows-x64-Setup.exe** from Assets and run it. The per-user installer includes Python and all Python packages. Existing projects and preferences stay in `%LOCALAPPDATA%\DataScope`.
3. For a portable copy, extract all of **DataScope-1.1.0-Windows-x64-Portable.zip** and run **DataScope.exe**. Keep the DLLs, `app` and `runtime` folders together.

Windows 11 normally includes the [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). If it is missing, install the Evergreen Runtime before launching. The workspace runs locally. PDF and Excel reports containing chart images still require a compatible local Chromium browser. Interactive HTML exports work offline.

### Verify your download

The executable and installer are unsigned. Windows may show an unknown publisher warning. Compare the output of the following PowerShell command with **SHA256SUMS.txt** in Assets.

```powershell
Get-FileHash .\DataScope-1.1.0-Windows-x64-Setup.exe -Algorithm SHA256
```

[Usage guide](https://github.com/Anomerus/DataScope/blob/v1.1.0/README.md) · [Report an issue](https://github.com/Anomerus/DataScope/issues)
