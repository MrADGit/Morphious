// Hey Claude taskbar launcher. Pin it to the taskbar (or use the Start menu shortcut).
//
//   HeyClaude.exe                     open the chat. If Hey Claude isn't running, start it first, then open the
//                                     chat once it's ready.
//   HeyClaude.exe --install-shortcut  create the Start menu shortcut "Hey Claude" (icon + app ID), which you
//                                     can pin to the taskbar. Its app ID matches the chat window's, so the open
//                                     chat shows up under the pinned icon.
//
// It finds Hey Claude through its tray icon's hidden window (class "HeyClaudeTray", see tray.py) and posts it
// WM_APP+1. Hey Claude is started through its "Hey Claude" scheduled task, or directly with the .venv's
// pythonw.exe if there is no task. It never runs for more than about 90 seconds and has no window of its own.
//
// Build: launcher\build.ps1 (uses the C# compiler that ships with Windows' .NET Framework).
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

static class HeyClaudeLauncher
{
    const string AppId = "HeyClaude.App";
    const string TrayClass = "HeyClaudeTray";
    const uint WM_OPEN_CHAT = 0x8001;

    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr FindWindowW(string cls, string title);
    [DllImport("user32.dll")] static extern bool PostMessageW(IntPtr hwnd, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(int pid);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out int pid);
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] static extern int SetCurrentProcessExplicitAppUserModelID(string id);

    static string Root { get { return Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..")); } }

    [STAThread]
    static int Main(string[] args)
    {
        SetCurrentProcessExplicitAppUserModelID(AppId);
        if (args.Length > 0 && args[0] == "--install-shortcut")
            return InstallShortcut();

        IntPtr tray = FindWindowW(TrayClass, null);
        if (tray == IntPtr.Zero)
        {
            Start();
            for (int i = 0; i < 180 && tray == IntPtr.Zero; i++)   // up to 90 s while the speech models load
            {
                Thread.Sleep(500);
                tray = FindWindowW(TrayClass, null);
            }
            if (tray == IntPtr.Zero) return 1;
            Thread.Sleep(1500);                                     // let the chat window finish building
        }
        int pid;
        GetWindowThreadProcessId(tray, out pid);
        AllowSetForegroundWindow(pid);                              // the chat may take focus from us
        PostMessageW(tray, WM_OPEN_CHAT, IntPtr.Zero, IntPtr.Zero);
        return 0;
    }

    static void Start()
    {
        if (Run("schtasks.exe", "/run /tn \"Hey Claude\"") == 0) return;
        string pyw = Path.Combine(Root, ".venv\\Scripts\\pythonw.exe");
        string script = Path.Combine(Root, "hey_claude.py");
        if (File.Exists(pyw) && File.Exists(script))
        {
            var psi = new ProcessStartInfo(pyw, "\"" + script + "\"");
            psi.WorkingDirectory = Root;
            psi.UseShellExecute = false;
            Process.Start(psi);
        }
    }

    static int Run(string exe, string arguments)
    {
        try
        {
            var psi = new ProcessStartInfo(exe, arguments);
            psi.CreateNoWindow = true;
            psi.UseShellExecute = false;
            using (var p = Process.Start(psi)) { p.WaitForExit(15000); return p.HasExited ? p.ExitCode : -1; }
        }
        catch { return -1; }
    }

    // ---- Start menu shortcut with the app ID (IShellLink + IPropertyStore)
    static int InstallShortcut()
    {
        string exe = Process.GetCurrentProcess().MainModule.FileName;
        string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs));
        string lnk = Path.Combine(dir, "Hey Claude.lnk");
        var link = (IShellLinkW)new ShellLink();
        link.SetPath(exe);
        link.SetWorkingDirectory(Path.GetDirectoryName(exe));
        link.SetDescription("Open the Hey Claude chat (starts Hey Claude if it isn't running)");
        link.SetIconLocation(Path.Combine(Path.GetDirectoryName(exe), "hey-claude.ico"), 0);
        var store = (IPropertyStore)link;
        var key = new PropertyKey(new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), 5);   // System.AppUserModel.ID
        var value = new PropVariant(AppId);
        store.SetValue(ref key, ref value);
        store.Commit();
        value.Clear();
        ((IPersistFile)link).Save(lnk, true);
        Console.WriteLine(lnk);
        return 0;
    }

    [ComImport, Guid("00021401-0000-0000-C000-000000000046")] class ShellLink { }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
    interface IShellLinkW
    {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder f, int n, IntPtr fd, int flags);
        void GetIDList(out IntPtr pidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int n);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int n);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int n);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetHotkey(out short k);
        void SetHotkey(short k);
        void GetShowCmd(out int c);
        void SetShowCmd(int c);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int n, out int i);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, int r);
        void Resolve(IntPtr hwnd, int flags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
    }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("0000010b-0000-0000-C000-000000000046")]
    interface IPersistFile
    {
        void GetClassID(out Guid c);
        [PreserveSig] int IsDirty();
        void Load([MarshalAs(UnmanagedType.LPWStr)] string f, int mode);
        void Save([MarshalAs(UnmanagedType.LPWStr)] string f, bool remember);
        void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string f);
        void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string f);
    }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    interface IPropertyStore
    {
        void GetCount(out uint n);
        void GetAt(uint i, out PropertyKey k);
        void GetValue(ref PropertyKey k, out PropVariant v);
        void SetValue(ref PropertyKey k, ref PropVariant v);
        void Commit();
    }

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct PropertyKey
    {
        public Guid fmtid; public uint pid;
        public PropertyKey(Guid f, uint p) { fmtid = f; pid = p; }
    }

    [StructLayout(LayoutKind.Sequential)]
    struct PropVariant
    {
        public ushort vt; public ushort r1, r2, r3; public IntPtr p; public IntPtr p2;
        public PropVariant(string s) { vt = 31; r1 = r2 = r3 = 0; p = Marshal.StringToCoTaskMemUni(s); p2 = IntPtr.Zero; }  // VT_LPWSTR
        public void Clear() { if (p != IntPtr.Zero) { Marshal.FreeCoTaskMem(p); p = IntPtr.Zero; } }
    }
}
