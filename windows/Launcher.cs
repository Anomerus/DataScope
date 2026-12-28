using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("DataScope")]
[assembly: AssemblyProduct("DataScope")]
[assembly: AssemblyCompany("DataScope contributors")]
[assembly: AssemblyVersion("1.0.0.0")]

internal static class Launcher
{
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string LogPath = Path.Combine(
        Environment.GetEnvironmentVariable("DATASCOPE_HOME") ??
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                     "DataScope"), "launcher.log");
    static Process server;
    static string url;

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
        var start = new ProcessStartInfo(Path.Combine(Root, @"runtime\python.exe"),
                                        "-B -X utf8 serve.py " + port) {
            WorkingDirectory = Path.Combine(Root,"app"),
            UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardInput = true, RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        server = Process.Start(start);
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
            request.AllowAutoRedirect = false;
            request.Timeout = 500;
            using (var response = request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
                return reader.ReadToEnd().Trim() == "ok" && !server.HasExited;
        } catch (WebException) { return false; }
    }

    private static int Run(EventWaitHandle reopen, bool headless)
    {
        StartServer();
        var clock = Stopwatch.StartNew();
        if (headless) {
            while (!Ready()) {
                if (server.HasExited || clock.Elapsed.TotalSeconds > 90) return 1;
                Thread.Sleep(200);
            }
            Console.WriteLine(url);
            Console.Out.Flush();
            Console.ReadLine();
            return 0;
        }
        Application.EnableVisualStyles();
        var form = new Form {
            Text = "DataScope", Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath),
            ClientSize = new Size(452, 226), FormBorderStyle = FormBorderStyle.FixedSingle,
            MaximizeBox = false, StartPosition = FormStartPosition.CenterScreen,
            BackColor = Color.FromArgb(24,28,35), ForeColor = Color.White,
            Font = new Font("Segoe UI", 10)
        };
        var mark = new PictureBox { Image = form.Icon.ToBitmap(), Left = 25, Top = 26,
                                    Width = 36, Height = 36, SizeMode = PictureBoxSizeMode.Zoom };
        var title = new Label { Text = "DataScope", Left = 71, Top = 23, Width = 330,
                                Height = 38, Font = new Font("Segoe UI",18,FontStyle.Bold) };
        var status = new Label { Left = 26, Top = 82, Width = 400, Height = 28,
                                 Text = "Starting your local workspace..." };
        var hint = new Label { Left = 26, Top = 110, Width = 410, Height = 35,
                               ForeColor = Color.FromArgb(180,191,208),
                               Text = "Keep this window open while working in your browser." };
        var open = new Button { Left = 26, Top = 161, Width = 260, Height = 41,
                                Text = "Open workspace", Enabled = false,
                                FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(70,98,209) };
        open.FlatAppearance.BorderSize = 0;
        var stop = new Button { Left = 300, Top = 161, Width = 124, Height = 41,
                                Text = "Stop", FlatStyle = FlatStyle.Flat };
        stop.FlatAppearance.BorderColor = Color.FromArgb(75,85,103);
        open.Click += (sender,e) => {
            try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); }
            catch (Exception ex) { Log(ex.Message); hint.Text = "Open the local address above in your browser."; }
        };
        stop.Click += (sender,e) => form.Close();
        form.FormClosing += (sender,e) => {
            if (open.Enabled && e.CloseReason == CloseReason.UserClosing)
                e.Cancel = MessageBox.Show(form,"Save your project before stopping. Stop DataScope now?",
                    "DataScope",MessageBoxButtons.YesNo, MessageBoxIcon.Question,
                    MessageBoxDefaultButton.Button2) != DialogResult.Yes;
        };
        form.Controls.AddRange(new Control[]{mark,title,status,hint,open,stop});
        var timer = new System.Windows.Forms.Timer { Interval = 300 };
        timer.Tick += (sender,e) => {
            if (server.HasExited || (!open.Enabled && clock.Elapsed.TotalSeconds > 90)) {
                timer.Stop();
                open.Enabled = false;
                MessageBox.Show(form,"DataScope could not stay running. See " + LogPath, "DataScope");
                form.Close();
            } else if (!open.Enabled && Ready()) {
                status.Text = "Running locally    " + url;
                status.ForeColor = Color.FromArgb(75,218,175);
                open.Enabled = true;
                open.PerformClick();
            } else if (reopen.WaitOne(0)) {
                form.WindowState = FormWindowState.Normal;
                form.Activate();
                if (open.Enabled) open.PerformClick();
            }
        };
        timer.Start();
        Application.Run(form);
        timer.Dispose();
        return 0;
    }

    [STAThread]
    private static int Main(string[] args)
    {
        bool headless = Array.IndexOf(args,"--headless") >= 0;
        try {
            bool first;
            using (var instance = new Mutex(true, @"Local\DataScopeStudio", out first))
            using (var reopen = new EventWaitHandle(false,EventResetMode.AutoReset,@"Local\DataScopeOpen")) {
                if (!first) { if (!headless) reopen.Set(); return headless ? 2 : 0; }
                try { return Run(reopen,headless); }
                finally {
                    if (server != null && !server.HasExited) {
                        server.StandardInput.Close();
                        server.WaitForExit(10000);
                    }
                }
            }
        } catch (Exception ex) {
            Log(ex.Message);
            if (!headless) MessageBox.Show("Could not start DataScope. Extract the full package or reinstall.\n" + ex.Message,"DataScope");
            return 1;
        }
    }
}
