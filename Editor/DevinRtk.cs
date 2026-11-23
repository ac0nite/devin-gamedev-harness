using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using UnityEditor;
using UnityEngine;
using UnityEngine.Networking;

namespace DevinHarness.EditorTools
{
    /// <summary>
    /// Установка и проверка бинаря rtk-oss для плагина tool-rtk.
    /// macOS/Linux — вендоренный install.sh из плагина (сам скачивает ассет
    /// релиза и checksums.txt, проверяет SHA-256). Windows — прямая загрузка
    /// zip + checksums.txt с проверкой SHA-256 и распаковкой в
    /// %LOCALAPPDATA%/devin-harness/bin. Телеметрия не включается.
    /// </summary>
    public static class DevinRtk
    {
        public const string PluginId = "tool-rtk";
        public const string PluginPath = "plugins/tool-rtk";

        /// <summary>rtk в каталоге установки, затем в PATH и известных
        /// каталогах; null если не найден. InstallDir первым: после Install
        /// Verify должен проверять наш бинарь, а не чужой rtk из PATH.</summary>
        public static string FindBinary()
        {
            var exe = Application.platform == RuntimePlatform.WindowsEditor ? "rtk.exe" : "rtk";
            var own = Path.Combine(InstallDir(), exe);
            try { if (File.Exists(own)) return own; } catch { }
            var pathVar = Environment.GetEnvironmentVariable("PATH") ?? string.Empty;
            foreach (var dir in pathVar.Split(Path.PathSeparator))
            {
                try
                {
                    var c = Path.Combine(dir, exe);
                    if (File.Exists(c)) return c;
                }
                catch { }
            }
            var candidates = Application.platform == RuntimePlatform.WindowsEditor
                ? new string[0]
                : new[] { "/opt/homebrew/bin/" + exe,
                          "/usr/local/bin/" + exe };
            foreach (var c in candidates)
            {
                try { if (File.Exists(c)) return c; } catch { }
            }
            return null;
        }

        /// <summary>Каталог, куда ставится бинарь на текущей ОС.</summary>
        public static string InstallDir()
        {
            if (Application.platform == RuntimePlatform.WindowsEditor)
            {
                return Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.LocalApplicationData),
                    "devin-harness", "bin");
            }
            return Path.Combine(Environment.GetFolderPath(
                Environment.SpecialFolder.UserProfile), ".local", "bin");
        }

        /// <summary>"v1.2.0" / "rtk 1.2.0" / "1.2.0" → "1.2.0"; null при мусоре.</summary>
        public static string ParseVersion(string s)
        {
            if (string.IsNullOrEmpty(s)) return null;
            var m = Regex.Match(s.Trim(), @"(\d+)\.(\d+)(?:\.(\d+))?");
            return m.Success ? m.Value : null;
        }

        /// <summary>Семантическое сравнение версий: -1/0/1; null трактуется как 0.0.0.</summary>
        public static int CompareVersions(string a, string b)
        {
            var va = VersionOf(a);
            var vb = VersionOf(b);
            return va.CompareTo(vb);
        }

        private static Version VersionOf(string s)
        {
            var p = ParseVersion(s);
            return p != null ? new Version(p) : new Version(0, 0, 0);
        }

        /// <summary>Версия установленного бинаря (`rtk --version` → "rtk X.Y.Z"); null при ошибке.</summary>
        public static string InstalledVersion(string binPath)
        {
            string outp;
            return DevinCli.TryRun(binPath, "--version", 10000, out outp)
                ? ParseVersion(outp) : null;
        }

        /// <summary>
        /// Установка пинованной версии; возвращает путь к бинарю при успехе,
        /// иначе null. Вывод установщика пишется в Logs/rtk-install-*.log.
        /// </summary>
        public static string Install(string packageRoot, string pinnedVersion, out string logPath)
        {
            var version = ParseVersion(pinnedVersion);
            if (version == null)
            {
                logPath = null;
                return null;
            }
            var logDir = Path.Combine(DevinConfigIO.ProjectRoot, "Logs");
            Directory.CreateDirectory(logDir);
            logPath = Path.Combine(logDir, "rtk-install-" +
                DateTime.Now.ToString("yyyyMMdd-HHmmss") + ".log");
            string outp;
            if (Application.platform == RuntimePlatform.WindowsEditor)
            {
                outp = InstallWindows(version);
            }
            else
            {
                outp = InstallPosix(packageRoot, version);
            }
            File.WriteAllText(logPath, outp ?? string.Empty);
            var bin = FindBinary();
            return bin != null && Verify(bin, version) == null ? bin : null;
        }

        /// <summary>macOS/Linux: вендоренный install.sh с RTK_VERSION/RTK_EDITION=oss.</summary>
        private static string InstallPosix(string packageRoot, string version)
        {
            var script = Path.Combine(packageRoot, PluginPath, "vendor", "install.sh");
            if (!File.Exists(script)) return "vendored install.sh not found: " + script;
            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = "/bin/sh",
                    Arguments = "\"" + script + "\"",
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };
                // RTK_* из окружения Editor чистим полностью: унаследованные
                // RTK_SKIP_CHECKSUM/RTK_EDITION ослабили бы проверку или пин.
                var stale = new List<string>();
                foreach (string key in psi.Environment.Keys)
                {
                    if (key.StartsWith("RTK_", StringComparison.Ordinal)) stale.Add(key);
                }
                foreach (var key in stale)
                {
                    psi.Environment.Remove(key);
                }
                psi.Environment["RTK_VERSION"] = "v" + version;
                psi.Environment["RTK_EDITION"] = "oss";
                psi.Environment["RTK_INSTALL_DIR"] = InstallDir();
                using (var p = Process.Start(psi))
                {
                    if (p == null) return "failed to start sh";
                    var sb = new StringBuilder();
                    p.OutputDataReceived += (s, e) => { if (e.Data != null) sb.AppendLine(e.Data); };
                    p.ErrorDataReceived += (s, e) => { if (e.Data != null) sb.AppendLine(e.Data); };
                    p.BeginOutputReadLine();
                    p.BeginErrorReadLine();
                    if (!p.WaitForExit(120000))
                    {
                        try { p.Kill(); } catch { }
                        return sb.ToString() + "\ninstall timed out";
                    }
                    p.WaitForExit();
                    return sb.ToString() + "\nexit=" + p.ExitCode;
                }
            }
            catch (Exception e) { return "install failed: " + e.Message; }
        }

        /// <summary>Windows: zip + checksums.txt с GitHub, проверка SHA-256, распаковка rtk.exe.</summary>
        private static string InstallWindows(string version)
        {
            var tag = "v" + version;
            var asset = "rtk-oss-x86_64-pc-windows-msvc.zip";
            var baseUrl = "https://github.com/rtk-ai/rtk/releases/download/" + tag + "/";
            var tmp = Path.Combine(Path.GetTempPath(), "rtk-" + Guid.NewGuid().ToString("n"));
            try
            {
                Directory.CreateDirectory(tmp);
                var zipPath = Path.Combine(tmp, asset);
                var sumsPath = Path.Combine(tmp, "checksums.txt");
                if (!Download(baseUrl + "checksums.txt", sumsPath))
                    return "failed to download checksums.txt";
                if (!Download(baseUrl + asset, zipPath))
                    return "failed to download " + asset;
                var expected = ExpectedSha(sumsPath, asset);
                if (expected == null) return "checksum for " + asset + " not in checksums.txt";
                var actual = Sha256(zipPath);
                if (!string.Equals(expected, actual, StringComparison.OrdinalIgnoreCase))
                    return "checksum mismatch expected=" + expected + " actual=" + actual;
                var dest = InstallDir();
                Directory.CreateDirectory(dest);
                using (var zip = ZipFile.OpenRead(zipPath))
                {
                    foreach (var e in zip.Entries)
                    {
                        if (e.FullName.IndexOf("..") >= 0 || e.FullName.StartsWith("/"))
                            return "unsafe entry in archive: " + e.FullName;
                        if (e.Name.Equals("rtk.exe", StringComparison.OrdinalIgnoreCase))
                        {
                            e.ExtractToFile(Path.Combine(dest, "rtk.exe"), true);
                        }
                    }
                }
                return "installed " + asset + " to " + dest;
            }
            catch (Exception e) { return "install failed: " + e.Message; }
            finally { try { Directory.Delete(tmp, true); } catch { } }
        }

        private static bool Download(string url, string path)
        {
            try
            {
                using (var req = UnityWebRequest.Get(url))
                {
                    req.downloadHandler = new DownloadHandlerFile(path);
                    req.timeout = 60;
                    req.SetRequestHeader("User-Agent", "devin-harness");
                    var op = req.SendWebRequest();
                    try
                    {
                        while (!op.isDone)
                        {
                            EditorUtility.DisplayProgressBar(
                                "devin-harness", "Скачивание " + Path.GetFileName(path), op.progress);
                            Thread.Sleep(10);
                        }
                    }
                    finally { EditorUtility.ClearProgressBar(); }
                    return req.result == UnityWebRequest.Result.Success;
                }
            }
            catch { EditorUtility.ClearProgressBar(); return false; }
        }

        private static string ExpectedSha(string sumsPath, string asset)
        {
            foreach (var line in File.ReadAllLines(sumsPath))
            {
                var parts = line.Trim().Split(new[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
                // sha256sum -b пишет "hash  *name" — снимаем '*', имя сравниваем без регистра.
                if (parts.Length == 2 && string.Equals(parts[1].TrimStart('*'), asset,
                        StringComparison.OrdinalIgnoreCase)) return parts[0];
            }
            return null;
        }

        private static string Sha256(string path)
        {
            using (var sha = SHA256.Create())
            using (var fs = File.OpenRead(path))
            {
                return BitConverter.ToString(sha.ComputeHash(fs)).Replace("-", "").ToLowerInvariant();
            }
        }

        /// <summary>Проверка бинаря: --version == pin, `rtk gain` и
        /// `rtk rewrite "git status"` работают (код 0 или 3). null = всё ок.</summary>
        public static string Verify(string binPath, string pinnedVersion)
        {
            var v = InstalledVersion(binPath);
            if (v == null) return "rtk --version не сработал";
            if (CompareVersions(v, pinnedVersion) != 0)
                return "версия " + v + " != " + pinnedVersion;
            string outp;
            if (!DevinCli.TryRun(binPath, "gain", 15000, out outp))
                return "rtk gain не сработал";
            var rw = RunWithExit(binPath, "rewrite \"git status\"", 15000, out outp);
            if ((rw != 0 && rw != 3) || string.IsNullOrEmpty(outp))
                return "rtk rewrite вернул код " + rw;
            return null;
        }

        private static int RunWithExit(string exe, string args, int timeoutMs, out string output)
        {
            output = string.Empty;
            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = exe,
                    Arguments = args,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    RedirectStandardInput = true,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };
                using (var p = Process.Start(psi))
                {
                    if (p == null) return -1;
                    var sb = new StringBuilder();
                    p.OutputDataReceived += (s, e) => { if (e.Data != null) sb.AppendLine(e.Data); };
                    p.ErrorDataReceived += (s, e) => { if (e.Data != null) sb.AppendLine(e.Data); };
                    p.BeginOutputReadLine();
                    p.BeginErrorReadLine();
                    p.StandardInput.Close();
                    if (!p.WaitForExit(timeoutMs))
                    {
                        try { p.Kill(); } catch { }
                        output = sb.ToString();
                        return -1;
                    }
                    p.WaitForExit();  // дожидается сброса асинхронных stdout/stderr
                    output = sb.ToString();
                    return p.ExitCode;
                }
            }
            catch { return -1; }
        }

        /// <summary>Удаление установленного бинаря (сам файл; ~/.local/bin не трогаем).</summary>
        public static bool Remove(string binPath)
        {
            try
            {
                if (!string.IsNullOrEmpty(binPath) && File.Exists(binPath))
                {
                    File.Delete(binPath);
                }
                return true;
            }
            catch { return false; }
        }
    }
}
