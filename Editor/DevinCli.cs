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
                    UseShellExecute = false,
                    CreateNoWindow = true
                };
                using (var p = Process.Start(psi))
                {
                    if (p == null) return false;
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

        public static string UnityVersion()
        {
            string outp;
            return HasUnity && TryRun(UnityPath, "version", 10000, out outp) ? outp.Trim() : null;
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

        /// <summary>Launch interactive `devin` TUI in projectRoot via system terminal.</summary>
        public static bool OpenTerminal(string projectRoot)
        {
            string devin = HasDevin ? DevinPath : "devin";
            string inner = "cd \"" + projectRoot + "\" && \"" + devin + "\"";
            try
            {
                if (Application.platform == RuntimePlatform.OSXEditor)
                {
                    Process.Start("osascript", "-e \"tell application \"Terminal\" to do script \"" +
                        inner.Replace("\"", "\\\"") + "\"\"");
                    return true;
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
    }
}
