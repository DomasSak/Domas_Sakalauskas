// DeskLink.exe: a small launcher so the PC link (auto_brightness.py) runs in the
// background under its own name and icon, in Task Manager and in Startup apps.
//
// Double-click: asks once whether to start with Windows (HKCU Run value "DeskLink"),
// then runs the script with the installed Python loaded into this process (no window,
// no pythonw.exe). Windows starts it with --autostart. If the script exits, DeskLink
// starts itself again after 30 s.
//
// Build (no extra tools; .NET Framework's compiler is part of Windows):
//   C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe ^
//     /win32icon:..\desklink.ico /out:..\DeskLink.exe DeskLink.cs
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("DeskLink")]
[assembly: AssemblyDescription("DeskLink")]
[assembly: AssemblyProduct("DeskLink")]
[assembly: AssemblyCompany("Desk CO2 monitor")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

static class DeskLink {
  const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";

  static string FindPythonw() {
    foreach (string d in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';')) {
      try {
        string p = Path.Combine(d.Trim(), "pythonw.exe");
        if (d.Trim().Length > 0 && File.Exists(p) && !p.ToLower().Contains("windowsapps")) return p;
      } catch (ArgumentException) { }
    }
    string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    foreach (string v in new[] { "Python314", "Python313", "Python312", "Python311" }) {
      string p = Path.Combine(local, @"Programs\Python", v, "pythonw.exe");
      if (File.Exists(p)) return p;
    }
    return "pythonw.exe";
  }

  [STAThread]
  static int Main(string[] args) {
    bool auto = Array.IndexOf(args, "--autostart") >= 0;
    string exe = Application.ExecutablePath, dir = Path.GetDirectoryName(exe);
    string script = Path.Combine(dir, "auto_brightness.py");
    if (!File.Exists(script)) {
      MessageBox.Show("auto_brightness.py not found next to DeskLink.exe.", "DeskLink", MessageBoxButtons.OK, MessageBoxIcon.Error);
      return 1;
    }
    if (!auto) {  // offered on a double-click, also while it's already running
      using (RegistryKey k = Registry.CurrentUser.OpenSubKey(RunKey, true)) {
        string want = "\"" + exe + "\" --autostart";
        if (k != null && (k.GetValue("DeskLink") as string) != want &&
            MessageBox.Show("Start DeskLink automatically when you sign in to Windows?", "DeskLink",
                            MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes)
          k.SetValue("DeskLink", want);
      }
    }
    bool first;
    var mutex = new Mutex(true, @"Local\DeskLinkLauncher", out first);
    if (!first) {
      if (!auto) MessageBox.Show("DeskLink is already running.", "DeskLink", MessageBoxButtons.OK, MessageBoxIcon.Information);
      return 0;
    }
    // Python runs inside this process (python3xx.dll + Py_Main), so Task Manager shows one
    // DeskLink row with our icon instead of a separate pythonw.exe with Python's icon.
    string pyDir = Path.GetDirectoryName(FindPythonw());
    string dll = null;
    if (!string.IsNullOrEmpty(pyDir))
      foreach (string f in Directory.GetFiles(pyDir, "python3*.dll"))
        if (!Path.GetFileName(f).Equals("python3.dll", StringComparison.OrdinalIgnoreCase)) dll = f;
    if (dll == null) {
      if (!auto) MessageBox.Show("Couldn't find Python (python3xx.dll).", "DeskLink", MessageBoxButtons.OK, MessageBoxIcon.Error);
      return 1;
    }
    SetDllDirectory(pyDir);
    Environment.SetEnvironmentVariable("PYTHONHOME", pyDir);
    Environment.CurrentDirectory = Path.GetDirectoryName(dir);
    IntPtr h = LoadLibrary(dll);
    var main = (PyMain)Marshal.GetDelegateForFunctionPointer(GetProcAddress(h, "Py_Main"), typeof(PyMain));
    main(2, new[] { exe, script });
    // The script ended (crash or exit): start a fresh DeskLink after 30 s, since Python
    // can't be restarted cleanly inside the same process.
    mutex.ReleaseMutex();
    Thread.Sleep(30000);
    Process.Start(exe, "--autostart");
    return 0;
  }

  [UnmanagedFunctionPointer(CallingConvention.Cdecl, CharSet = CharSet.Unicode)]
  delegate int PyMain(int argc, [MarshalAs(UnmanagedType.LPArray, ArraySubType = UnmanagedType.LPWStr)] string[] argv);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool SetDllDirectory(string dir);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr LoadLibrary(string path);
  [DllImport("kernel32.dll", CharSet = CharSet.Ansi)] static extern IntPtr GetProcAddress(IntPtr h, string name);
}
