using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using System.Threading.Tasks;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("DataScope")]
[assembly: AssemblyProduct("DataScope")]
[assembly: AssemblyCompany("DataScope contributors")]
[assembly: AssemblyVersion("1.2.0.0")]

internal static class Launcher
{
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string LogPath = Path.Combine(
        Environment.GetEnvironmentVariable("DATASCOPE_HOME") ??
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                     "DataScope"), "launcher.log");
    static Process server;
    static string url;
    static readonly string Secret = NewSession();

    static string NewSession()
    {
        var bytes = new byte[32];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
            rng.GetBytes(bytes);
        return BitConverter.ToString(bytes).Replace("-", "");
    }

    private static void Log(string message)
    {
        if (String.IsNullOrEmpty(message)) return;
        try {
            Directory.CreateDirectory(Path.GetDirectoryName(LogPath));
            if (File.Exists(LogPath) && new FileInfo(LogPath).Length > 512000)
                File.WriteAllText(LogPath, "");
            File.AppendAllText(LogPath, DateTime.Now.ToString("s") + " " + message + Environment.NewLine);
        } catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private static void StartServer()
    {
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        int port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        url = "http://127.0.0.1:" + port + "/";
#if SOURCE_BUILD
        string repo = Path.GetFullPath(Path.Combine(Root, @"..\.."));
        var start = new ProcessStartInfo(Path.Combine(repo, @".venv\Scripts\python.exe"),
                                        @"-B -X utf8 windows\serve.py " + port) {
            WorkingDirectory = repo,
#else
        var start = new ProcessStartInfo(Path.Combine(Root, @"runtime\python.exe"),
                                        "-B -X utf8 serve.py " + port) {
            WorkingDirectory = Path.Combine(Root,"app"),
#endif
            UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardInput = true, RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        server = Process.Start(start);
        server.StandardInput.WriteLine(Secret);
        server.StandardInput.Flush();
        server.ErrorDataReceived += (sender, e) => Log(e.Data);
        server.OutputDataReceived += (sender, e) => { };
        server.BeginErrorReadLine();
        server.BeginOutputReadLine();
    }

    private static bool Ready()
    {
        try {
            var request = WebRequest.CreateHttp(url + "_stcore/health");
            request.Proxy = null;
            request.Headers[HttpRequestHeader.Cookie] = "datascope_session=" + Secret;
            request.AllowAutoRedirect = false;
            request.Timeout = 500;
            using (var response = request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
                return reader.ReadToEnd().Trim() == "ok" && !server.HasExited;
        } catch (WebException) { return false; }
    }

    private static void RunDesktop(EventWaitHandle reopen)
    {
        Application.EnableVisualStyles();
        using (var form = new Workspace(reopen))
            Application.Run(form);
    }

    private sealed class Workspace : Form
    {
        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr window, int attribute, ref int value, int size);

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            const int UseImmersiveDarkMode = 20;
            int enabled = 1;
            DwmSetWindowAttribute(Handle, UseImmersiveDarkMode, ref enabled, sizeof(int));
        }

        private readonly EventWaitHandle reopen;
        private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval = 300 };
        private readonly WebView2 view = new WebView2 {
            Dock = DockStyle.Fill, DefaultBackgroundColor = Color.FromArgb(16, 18, 22)
        };
        private readonly Label status = new Label {
            Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter,
            Text = "Opening your local workspace...",
            Font = new Font("Segoe UI", 12), ForeColor = Color.FromArgb(178, 191, 212)
        };
        private bool loaded, closing, confirmed;
        private bool maximized;
        private readonly string placement = Path.Combine(Path.GetDirectoryName(LogPath), "window.txt");

        private void RestorePlacement()
        {
            try {
                if (!File.Exists(placement)) return;
                var parts = File.ReadAllText(placement).Split(',');
                if (parts.Length != 5) return;
                var bounds = new Rectangle(int.Parse(parts[0]), int.Parse(parts[1]),
                    int.Parse(parts[2]), int.Parse(parts[3]));
                var area = Screen.FromRectangle(bounds).WorkingArea;
                if (!area.IntersectsWith(bounds)) return;
                bounds.Width = Math.Min(area.Width, Math.Max(bounds.Width, MinimumSize.Width));
                bounds.Height = Math.Min(area.Height, Math.Max(bounds.Height, MinimumSize.Height));
                bounds.X = Math.Max(area.Left, Math.Min(area.Right-bounds.Width, bounds.X));
                bounds.Y = Math.Max(area.Top, Math.Min(area.Bottom-bounds.Height, bounds.Y));
                WindowState = FormWindowState.Normal;
                StartPosition = FormStartPosition.Manual;
                Bounds = bounds;
                if (parts[4] == "1") WindowState = FormWindowState.Maximized;
            } catch (Exception ex) { Log(ex.Message); }
        }

        private void SavePlacement()
        {
            try {
                var r = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
                File.WriteAllText(placement, String.Join(",", r.X, r.Y, r.Width, r.Height, maximized ? 1 : 0));
            } catch (Exception ex) { Log(ex.Message); }
        }

        public Workspace(EventWaitHandle reopenEvent)
        {
            reopen = reopenEvent;
            Text = "DataScope";
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(16, 18, 22);
            MinimumSize = new Size(840, 560);
            var area = Screen.FromPoint(Cursor.Position).WorkingArea;
            Size = new Size(Math.Min(area.Width - 40, 1500), Math.Min(area.Height - 40, 980));
            if (area.Width <= 1440 || area.Height <= 900) WindowState = FormWindowState.Maximized;
            RestorePlacement();
            maximized = WindowState == FormWindowState.Maximized;
            Controls.Add(view);
            Controls.Add(status);
            status.Paint += (sender,e) => {
                int size = (int)(58 * e.Graphics.DpiX / 96);
                var bounds = new Rectangle((status.Width-size)/2, status.Height/2-size*2, size, size);
                e.Graphics.DrawIcon(Icon, bounds);
            };
            status.BringToFront();
            timer.Tick += CheckServer;
            Shown += Start;
            FormClosing += ConfirmClose;
            FormClosed += (s,e) => { timer.Dispose(); SavePlacement(); };
            Resize += (s,e) => {
                if (WindowState != FormWindowState.Minimized)
                    maximized = WindowState == FormWindowState.Maximized;
            };
        }

        private void Fail(string message)
        {
            if (IsDisposed || confirmed) return;
            confirmed = true;
            timer.Stop();
            MessageBox.Show(this, message, "DataScope", MessageBoxButtons.OK, MessageBoxIcon.Error);
            Close();
        }

        private async void Start(object sender, EventArgs args)
        {
            try {
                StartServer();
                timer.Start();
                string profile = Path.Combine(Path.GetDirectoryName(LogPath), "WebView2");
                var environment = await CoreWebView2Environment.CreateAsync(null, profile);
                if (IsDisposed) return;
                await view.EnsureCoreWebView2Async(environment);
                if (IsDisposed) return;
                var core = view.CoreWebView2;
                var session = core.CookieManager.CreateCookie("datascope_session", Secret, "127.0.0.1", "/");
                session.IsHttpOnly = true;
                session.SameSite = CoreWebView2CookieSameSiteKind.Lax;
                core.CookieManager.AddOrUpdateCookie(session);
                core.Settings.AreDevToolsEnabled = false;
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.AreBrowserAcceleratorKeysEnabled = false;
                core.Settings.AreDefaultContextMenusEnabled = false;
                core.Settings.IsGeneralAutofillEnabled = false;
                core.Settings.IsPasswordAutosaveEnabled = false;
                core.Settings.IsSwipeNavigationEnabled = false;
                core.Settings.IsWebMessageEnabled = false;
                core.Settings.AreHostObjectsAllowed = false;
                core.NewWindowRequested += (s,e) => e.Handled = true;
                core.PermissionRequested += (s,e) => e.State = CoreWebView2PermissionState.Deny;
                core.NavigationStarting += (s,e) => {
                    if (!e.Uri.StartsWith(url, StringComparison.Ordinal)) e.Cancel = true;
                };
                core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
                core.WebResourceRequested += (s,e) => {
                    string uri = e.Request.Uri;
                    if ((uri.StartsWith("http:", StringComparison.OrdinalIgnoreCase) ||
                         uri.StartsWith("https:", StringComparison.OrdinalIgnoreCase)) &&
                        !uri.StartsWith(url, StringComparison.Ordinal))
                        e.Response = environment.CreateWebResourceResponse(null, 403, "Local content only", "");
                };
                core.ProcessFailed += (s,e) => {
                    if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited ||
                        e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited)
                        BeginInvoke(new Action(() => Fail("The desktop view stopped. Reopen DataScope to continue.")));
                };
                core.NavigationCompleted += async (s,e) => {
                    if (e.IsSuccess && !loaded) {
                        // Keep the splash visible while Streamlit loads the initial project.
                        bool ready = false;
                        for (int attempt=0; attempt<200 && !IsDisposed && !confirmed; attempt++) {
                            try {
                                ready = await core.ExecuteScriptAsync("!!document.querySelector('.crumb')") == "true";
                                if (ready || await core.ExecuteScriptAsync("!!document.querySelector('[data-testid=stException], [data-testid=stAlert]')") == "true") break;
                            } catch (Exception ex) { Log(ex.Message); break; }
                            await Task.Delay(100);
                        }
                        if (IsDisposed || confirmed) return;
                        loaded = true;
                        if (ready) Log("Desktop ready");
                        status.Hide();
                        view.Focus();
                    } else if (!e.IsSuccess && !loaded && e.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled) {
                        BeginInvoke(new Action(() => Fail("Unable to display the workspace. See " + LogPath)));
                    }
                };
                var clock = Stopwatch.StartNew();
                while (!IsDisposed && !confirmed) {
                    if (await Task.Run(new Func<bool>(Ready))) {
                        if (!IsDisposed && !confirmed) core.Navigate(url);
                        return;
                    }
                    if (clock.Elapsed.TotalSeconds > 90)
                        throw new TimeoutException("Timed out waiting for the local server.");
                    await Task.Delay(250);
                }
            } catch (WebView2RuntimeNotFoundException) {
                Fail("DataScope needs Microsoft Edge WebView2 Runtime. Install or repair the Evergreen Runtime from Microsoft, then reopen DataScope.\r\n\r\nhttps://developer.microsoft.com/microsoft-edge/webview2/");
            } catch (Exception ex) {
                Log(ex.ToString());
                Fail("Could not start the desktop workspace.\r\n" + ex.Message + "\r\nSee " + LogPath);
            }
        }

        private void CheckServer(object sender, EventArgs e)
        {
            if (server.HasExited) {
                Fail("The local server stopped. See " + LogPath);
                return;
            }
            if (!reopen.WaitOne(0)) return;
            if (WindowState == FormWindowState.Minimized)
                WindowState = maximized ? FormWindowState.Maximized : FormWindowState.Normal;
            Activate();
            view.Focus();
        }

        private DialogResult AskToSave()
        {
            using (var dialog = new Form {
                Text = "DataScope", StartPosition = FormStartPosition.CenterParent,
                FormBorderStyle = FormBorderStyle.FixedDialog, ShowInTaskbar = false,
                MaximizeBox = false, MinimizeBox = false, AutoSize = true,
                AutoSizeMode = AutoSizeMode.GrowAndShrink, Padding = new Padding(18),
                Font = new Font("Segoe UI", 10)
            }) {
                var stack = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.TopDown, WrapContents = false };
                stack.Controls.Add(new Label { AutoSize = true, Text = "Save your changes before closing DataScope?", Margin = new Padding(4,4,4,18) });
                var row = new FlowLayoutPanel { AutoSize = true, WrapContents = false };
                var save = new Button { Name = "ConfirmSave", Text = "Save", DialogResult = DialogResult.Yes, AutoSize = true };
                var discard = new Button { Name = "ConfirmDiscard", Text = "Discard", DialogResult = DialogResult.No, AutoSize = true };
                var cancel = new Button { Name = "ConfirmCancel", Text = "Cancel", DialogResult = DialogResult.Cancel, AutoSize = true };
                row.Controls.AddRange(new Control[]{ save, discard, cancel });
                stack.Controls.Add(row);
                dialog.Controls.Add(stack);
                dialog.AcceptButton = save;
                dialog.CancelButton = cancel;
                return dialog.ShowDialog(this);
            }
        }

        private async Task<bool> SaveBeforeClosing()
        {
            // Only close after an explicit save has completed, including the first-name dialog.
            var core = view.CoreWebView2;
            var count = await core.ExecuteScriptAsync(
                "(() => {const c=document.querySelector('.crumb'), b=document.querySelector('.st-key-saveproject button'); if (!c||!b||b.disabled||document.querySelector('[role=dialog]')) return -1; b.click();return Number(c.dataset.saves);})()");
            int previous;
            if (!Int32.TryParse(count, out previous) || previous < 0) return false;
            // The name dialog disappears before Streamlit repaints the saved
            // project header. Give that rerun time to acknowledge the save.
            int idle = 0;
            bool naming = false;
            for (int i=0; i<600 && !IsDisposed && !confirmed; i++) {
                await Task.Delay(200);
                if (IsDisposed || confirmed) return false;
                string state = await core.ExecuteScriptAsync(
                    "(() => {const c=document.querySelector('.crumb');if (c && c.dataset.projectState==='clean' && Number(c.dataset.saves)>" + previous + ") return 1;if(document.querySelector('[role=dialog]'))return 2;return 0;})()");
                if (state=="1") return true;
                if (state=="2") { naming=true; idle=0; }
                else if (++idle >= (naming ? 15 : 75)) return false;
            }
            return false;
        }

        private async void ConfirmClose(object sender, FormClosingEventArgs e)
        {
            if (confirmed || !loaded || e.CloseReason == CloseReason.WindowsShutDown) return;
            e.Cancel = true;
            if (closing) return;
            closing = true;
            bool clean = false;
            try {
                var check = view.CoreWebView2.ExecuteScriptAsync(
                    "!!document.querySelector('.crumb[data-project-state=\"clean\"]')");
                if (await Task.WhenAny(check,Task.Delay(1500)) == check)
                    clean = await check == "true";
            } catch (Exception ex) { Log(ex.Message); }
            if (IsDisposed) return;
            if (!clean) {
                var action = AskToSave();
                if (action == DialogResult.Yes) {
                    try { clean = await SaveBeforeClosing(); }
                    catch (Exception ex) { Log(ex.Message); }
                }
                if (IsDisposed) return;
                if (!clean && action != DialogResult.No) {
                    closing = false;
                    return;
                }
            }
            confirmed = true;
            BeginInvoke(new Action(Close));
        }
    }

    [STAThread]
    private static int Main()
    {
        try {
            bool first;
            using (var instance = new Mutex(true, @"Local\DataScopeStudio", out first))
            using (var reopen = new EventWaitHandle(false,EventResetMode.AutoReset,@"Local\DataScopeOpen")) {
                if (!first) { reopen.Set(); return 0; }
                try { RunDesktop(reopen); }
                finally {
                    if (server != null && !server.HasExited) {
                        server.StandardInput.Close();
                        server.WaitForExit(10000);
                    }
                }
            }
            return 0;
        } catch (Exception ex) {
            Log(ex.Message);
            MessageBox.Show("Could not start DataScope. Extract the full package or reinstall.\n" + ex.Message,"DataScope");
            return 1;
        }
    }
}
