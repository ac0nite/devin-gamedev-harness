using System;
using System.Diagnostics;
using System.IO;
using UnityEngine;

namespace DevinHarness.EditorTools
{
    /// <summary>Detects and drives the devin / unity CLIs and Devin Desktop.</summary>
    public static class DevinCli
    {
        public static string DevinPath { get; private set; }
        public static string UnityPath { get; private set; }

        public static void Refresh()
        {
            DevinPath = FindOnPath("devin") ?? FindDevinInAppBundle();
            UnityPath = FindOnPath("unity") ?? PathInHome(".unity/bin/unity");
        }

        public static bool HasDevin
        {
            get { return !string.IsNullOrEmpty(DevinPath); }
        }

        public static bool HasUnity
        {
            get { return !string.IsNullOrEmpty(UnityPath); }
        }

        private static string FindOnPath(string name)
        {
            var paths = (Environment.GetEnvironmentVariable("PATH") ?? string.Empty).Split(Path.PathSeparator);
            var exe = name + (Application.platform == RuntimePlatform.WindowsEditor ? ".exe" : string.Empty);
            foreach (var dir in paths)
            {
                try
                {
                    var candidate = Path.Combine(dir, exe);
                    if (File.Exists(candidate)) return candidate;
                }
                catch { }
            }
            return null;
        }

        private static string PathInHome(string relative)
        {
            var candidate = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), relative);
            return File.Exists(candidate) ? candidate : null;
        }

        private static string FindDevinInAppBundle()
        {
            var app = "/Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin";
            return File.Exists(app) ? app : null;
        }

        /// <summary>Run a CLI command, return (exitCode, stdout+stderr). Never throws.</summary>
        public static bool TryRun(string exe, string arguments, int timeoutMs, out string output)
        {
            output = string.Empty;
            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = exe,
                    Arguments = arguments,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    RedirectStandardInput = true,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };
                using (var p = Process.Start(psi))
                {
                    if (p == null) return false;
                    p.StandardInput.Close(); // EOF: команды вида `devin update` ждут TTY-ввод
                    output = p.StandardOutput.ReadToEnd() + p.StandardError.ReadToEnd();
                    if (!p.WaitForExit(timeoutMs))
                    {
                        try { p.Kill(); } catch { }
                        return false;
                    }
                    return p.ExitCode == 0;
                }
            }
            catch
            {
                return false;
            }
        }

        public static string DevinVersion()
        {
            string outp;
            return HasDevin && TryRun(DevinPath, "version", 10000, out outp) ? outp.Trim() : null;
        }

        /// <summary>unity version печатает таблицу; берём только поле version.</summary>
        public static string UnityVersion()
        {
            if (!HasUnity) return null;
            string outp;
            if (!TryRun(UnityPath, "version", 10000, out outp)) return null;
            foreach (var line in outp.Split('\n'))
            {
                var parts = line.Trim().Split(new[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length == 2 && parts[0] == "version") return parts[1];
            }
            return outp.Split('\n')[0].Trim();
        }

        /// <summary>null = unknown, true = logged in, false = not logged in.</summary>
        public static bool? DevinAuthStatus()
        {
            if (!HasDevin) return null;
            string outp;
            if (!TryRun(DevinPath, "auth status", 15000, out outp)) return null;
            return outp.IndexOf("Not logged in", StringComparison.OrdinalIgnoreCase) < 0;
        }

        /// <summary>Open Devin Desktop on the project path (new window).</summary>
        public static bool OpenDesktop(string projectRoot)
        {
            if (!HasDevin) return false;
            try
            {
                Process.Start(new ProcessStartInfo
                {
                    FileName = DevinPath,
                    Arguments = "\"" + projectRoot + "\"",
                    UseShellExecute = false,
                    CreateNoWindow = true
                });
                return true;
            }
            catch { return false; }
        }

        /// <summary>Launch interactive `devin` (or devinArgs like "auth login") in projectRoot via system terminal.</summary>
        public static bool OpenTerminal(string projectRoot, string devinArgs = null)
        {
            string devin = HasDevin ? DevinPath : "devin";
            string inner = "cd \"" + projectRoot + "\" && \"" + devin + "\"" +
                           (string.IsNullOrEmpty(devinArgs) ? string.Empty : " " + devinArgs);
            try
            {
                if (Application.platform == RuntimePlatform.OSXEditor)
                {
                    // .command-файл первым: команды внутри скрипта не подвержены
                    // history expansion (`!` в путях ломает интерактивный zsh).
                    return OpenCommandFile(inner) || OpenMacTerminal(inner);
                }
                if (Application.platform == RuntimePlatform.WindowsEditor)
                {
                    Process.Start("cmd.exe", "/c start \"\" cmd /k \"" + inner + "\"");
                    return true;
                }
                Process.Start("x-terminal-emulator", "-e bash -lc \"" + inner + "\"");
                return true;
            }
            catch { return false; }
        }

        private static bool OpenMacTerminal(string inner)
        {
            try
            {
                var script = "tell application \"Terminal\" to do script \"" +
                             EscapeAppleScript(inner) + "\"";
                var psi = new ProcessStartInfo { FileName = "osascript", UseShellExecute = false, CreateNoWindow = true };
                psi.ArgumentList.Add("-e");
                psi.ArgumentList.Add(script);
                var p = Process.Start(psi);
                if (p == null) return false;
                p.WaitForExit(10000);
                return p.ExitCode == 0;
            }
            catch { return false; }
        }

        private static string EscapeAppleScript(string s)
        {
            return s.Replace("\\", "\\\\").Replace("\"", "\\\"");
        }

        /// <summary>Write a temp .command file and open it (Terminal handles .command). Path-safe against `!`.</summary>
        private static bool OpenCommandFile(string inner)
        {
            try
            {
                var path = Path.Combine(Path.GetTempPath(), "devin-launch-" +
                    Path.GetFileName(inner.GetHashCode().ToString("x8")) + ".command");
                File.WriteAllText(path, "#!/bin/bash\n" + inner + "\nexec $SHELL\n");
                Process.Start("/bin/chmod", "+x \"" + path + "\"").WaitForExit(5000);
                Process.Start("/usr/bin/open", "\"" + path + "\"");
                return true;
            }
            catch { return false; }
        }
    }
}
