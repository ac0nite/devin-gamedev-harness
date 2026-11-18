using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using DevinHarness.EditorTools.Json;

namespace DevinHarness.EditorTools
{
    /// <summary>Unity Editor menu «Devin →» — entry points for harness operations.</summary>
    public static class DevinMenu
    {
        private const string Root = "Devin/";

        [MenuItem(Root + "Инициализация")]
        public static void Initialize()
        {
            DevinCli.Refresh();
            var log = new List<string>();

            EnsureDevinCli(log);
            WarnIfNotAuthed(log);
            EnsureUnityCli(log);
            EnsurePipelinePackage(log);
            EnsureDevinDir(log);
            ApplyBaseline(log);
            ApplyUnityMcp(log);

            EditorUtility.DisplayDialog("Devin Harness — Инициализация",
                string.Join("\n", log) + "\n\nПлагины подхватятся со следующей сессии Devin.",
                "OK");
        }

        [MenuItem(Root + "Конфигурирование")]
        public static void Configure()
        {
            DevinConfigWindow.ShowWindow();
        }

        [MenuItem(Root + "Открыть Devin Desktop")]
        public static void OpenDesktop()
        {
            DevinCli.Refresh();
            if (!DevinCli.HasDevin)
            {
                if (!EditorUtility.DisplayDialog("Devin Harness",
                    "devin CLI не найден. Запустить «Инициализация»?", "Инициализация", "Отмена"))
                {
                    return;
                }
                Initialize();
                DevinCli.Refresh();
            }
            if (!DevinCli.OpenDesktop(DevinConfigIO.ProjectRoot))
            {
                EditorUtility.DisplayDialog("Devin Harness", "Не удалось запустить devin.", "OK");
            }
        }

        [MenuItem(Root + "Открыть Devin Terminal")]
        public static void OpenTerminal()
        {
            DevinCli.Refresh();
            if (!DevinCli.HasDevin)
            {
                EditorUtility.DisplayDialog("Devin Harness",
                    "devin CLI не найден. Сначала выполните «Инициализация».", "OK");
                return;
            }
            var auth = DevinCli.DevinAuthStatus();
            string devinArgs = null;
            if (auth == false)
            {
                if (!EditorUtility.DisplayDialog("Devin Harness",
                    "Требуется `devin auth login`. Открыть терминал для входа?", "Открыть", "Отмена"))
                {
                    return;
                }
                devinArgs = "auth login";
            }
            if (!DevinCli.OpenTerminal(DevinConfigIO.ProjectRoot, devinArgs))
            {
                EditorUtility.DisplayDialog("Devin Harness",
                    "Не удалось открыть терминал. Запустите `devin` вручную в папке проекта.", "OK");
            }
        }

        [MenuItem(Root + "Очистить настройки")]
        public static void Clean()
        {
            var pluginDirs = DevinConfigWindow.KnownPluginDirs();
            var artifacts = DevinConfigIO.FindMaterializedArtifacts(pluginDirs);
            var managed = DevinConfigWindow.ManagedPermissionUniverse();

            var items = new List<string>();
            if (File.Exists(DevinConfigIO.ConfigPath))
            {
                items.Add(HasManagedPermissions(managed)
                    ? ".devin/config.json (requiredPlugins, permissions)"
                    : ".devin/config.json (requiredPlugins)");
            }
            if (File.Exists(DevinConfigIO.McpLocalPath)) items.Add(".devin/mcp_config.local.json");
            var agents = Path.Combine(DevinConfigIO.ProjectRoot, "AGENTS.md");
            if (File.Exists(agents) && File.ReadAllText(agents).Contains(DevinConfigIO.AgentsBlockBegin))
            {
                items.Add("AGENTS.md (блок devin-harness)");
            }
            items.AddRange(MaterializedLabels(artifacts));
            if (items.Count == 0)
            {
                EditorUtility.DisplayDialog("Devin Harness", "Нечего очищать.", "OK");
                return;
            }
            if (!EditorUtility.DisplayDialog("Devin Harness — Очистить настройки",
                "Будет удалено:\n- " + string.Join("\n- ", items) +
                "\n\nUPM-пакет не затрагивается. Продолжить?", "Очистить", "Отмена"))
            {
                return;
            }
            DevinConfigIO.CleanManagedPermissions(managed);
            DevinConfigIO.CleanConfig();
            var catalog = DevinConfigWindow.LoadCatalog();
            if (catalog != null && catalog.McpServers.Count > 0)
            {
                foreach (var m in catalog.McpServers) DevinConfigIO.RemoveMcpServer(m.Id);
            }
            else
            {
                DevinConfigIO.RemoveMcpServer(DevinConfigIO.ManagedMcpServerId);
            }
            DevinConfigIO.RemoveAgentsBlock();
            DevinConfigIO.RemoveMaterializedArtifacts(artifacts);
            DevinConfigIO.CleanPluginHooks(pluginDirs);
            DevinConfigIO.PruneDevinDir();
            AssetDatabase.Refresh();
        }

        /// <summary>True when config.json holds a permission rule the catalog manages.</summary>
        private static bool HasManagedPermissions(ISet<string> managed)
        {
            var config = DevinConfigIO.ReadConfig();
            foreach (var list in DevinConfigIO.PermissionLists)
            {
                foreach (var rule in DevinConfigIO.GetPermissionRules(config, list))
                {
                    if (managed.Contains(rule)) return true;
                }
            }
            return false;
        }

        /// <summary>Dialog labels for materialized paths, grouped per .devin subdirectory.</summary>
        private static List<string> MaterializedLabels(List<string> artifacts)
        {
            var counts = new Dictionary<string, int>();
            var order = new List<string>();
            var prefix = DevinConfigIO.DevinDir + Path.DirectorySeparatorChar;
            foreach (var path in artifacts)
            {
                var rel = path.StartsWith(prefix, StringComparison.Ordinal)
                    ? path.Substring(prefix.Length)
                    : path;
                var sep = rel.IndexOf(Path.DirectorySeparatorChar);
                var top = sep > 0 ? rel.Substring(0, sep) : rel;
                if (!counts.ContainsKey(top)) order.Add(top);
                counts[top] = counts.ContainsKey(top) ? counts[top] + 1 : 1;
            }
            var labels = new List<string>();
            foreach (var top in order)
            {
                labels.Add(".devin/" + top +
                    (counts[top] > 1 ? " (" + counts[top] + " шт., плагины)" : " (плагины)"));
            }
            return labels;
        }

        [MenuItem(Root + "Обновление")]
        public static void Update()
        {
            DevinCli.Refresh();
            var lines = new List<string>();

            if (DevinCli.HasDevin)
            {
                var v = DevinCli.DevinVersion();
                lines.Add("devin CLI: " + (v ?? "не найден"));
                string outp;
                if (DevinCli.TryRun(DevinCli.DevinPath, "update", 120000, out outp))
                {
                    lines.Add("devin update: " + Tail(outp));
                }
                else
                {
                    lines.Add("devin update: не удалось — " + Tail(outp));
                }
            }
            else lines.Add("devin CLI: не найден");

            if (DevinCli.HasUnity)
            {
                var v = DevinCli.UnityVersion();
                lines.Add("unity CLI: " + (v ?? "?"));
                string outp;
                if (DevinCli.TryRun(DevinCli.UnityPath, "self-update", 120000, out outp))
                {
                    var tail = Tail(outp);
                    lines.Add("unity self-update: " + (tail.Length > 0 ? tail : "уже последняя версия"));
                }
                else
                {
                    lines.Add("unity self-update: не удалось — " + Tail(outp));
                }
            }
            else lines.Add("unity CLI: не найден");

            lines.Add("UPM-пакет: обновление через Unity Package Manager (re-resolve).");
            EditorUtility.DisplayDialog("Devin Harness — Обновление",
                string.Join("\n", lines), "OK");
        }

        /// <summary>Последние ~300 символов вывода без ANSI-escape — для диалогов.</summary>
        private static string Tail(string outp)
        {
            var t = System.Text.RegularExpressions.Regex.Replace(
                outp ?? string.Empty, "\\x1B\\[[0-9;?]*[a-zA-Z]", string.Empty).Trim();
            const int max = 300;
            if (t.Length > max) t = "…" + t.Substring(t.Length - max);
            return t.Length > 0 ? t : "OK";
        }

        private static void EnsureDevinCli(List<string> log)
        {
            DevinCli.Refresh();
            if (DevinCli.HasDevin)
            {
                log.Add("devin CLI: " + (DevinCli.DevinVersion() ?? DevinCli.DevinPath));
                return;
            }
            log.Add("devin CLI: не найден — будет установлен через install-скрипт");
            if (Application.platform == RuntimePlatform.OSXEditor ||
                Application.platform == RuntimePlatform.LinuxEditor)
            {
                string outp;
                if (DevinCli.TryRun("/bin/bash", "-lc \"curl -fsSL https://cli.devin.ai/install.sh | bash\"", 300000, out outp))
                {
                    DevinCli.Refresh();
                    log.Add("devin CLI: установлен");
                }
                else
                {
                    log.Add("devin CLI: установка не удалась — " + outp.Trim());
                }
            }
            else
            {
                log.Add("devin CLI: установите вручную (см. docs.devin.ai)");
            }
        }

        private static void WarnIfNotAuthed(List<string> log)
        {
            var auth = DevinCli.DevinAuthStatus();
            if (auth == false)
            {
                log.Add("auth: devin CLI не авторизован — Terminal-запуск и CLI-команды недоступны (нужен `devin auth login`)");
            }
            else if (auth == true)
            {
                log.Add("auth: devin CLI авторизован");
            }
        }

        private static void EnsureUnityCli(List<string> log)
        {
            if (DevinCli.HasUnity)
            {
                log.Add("unity CLI: " + (DevinCli.UnityVersion() ?? DevinCli.UnityPath));
            }
            else
            {
                log.Add("unity CLI: не найден — см. skill unity-cli для установки");
            }
        }

        private static void EnsurePipelinePackage(List<string> log)
        {
            var manifest = Path.Combine(DevinConfigIO.ProjectRoot, "Packages", "manifest.json");
            if (File.Exists(manifest) && File.ReadAllText(manifest).Contains("com.unity.pipeline"))
            {
                log.Add("com.unity.pipeline: присутствует");
            }
            else
            {
                log.Add("com.unity.pipeline: отсутствует — добавьте вручную или `unity pipeline install`");
            }
        }

        private static void EnsureDevinDir(List<string> log)
        {
            Directory.CreateDirectory(DevinConfigIO.DevinDir);
            log.Add(".devin/: создан");
        }

        private static void ApplyBaseline(List<string> log)
        {
            var catalog = DevinConfigWindow.LoadCatalog();
            if (catalog == null) { log.Add("catalog.json: не найден"); return; }
            var profile = catalog.FindProfile("default");
            if (profile == null) { log.Add("профиль default: не найден в catalog"); return; }
            // Exclusive choices win over profile plugin lists: an option's
            // pluginPath is present exactly when that option is selected.
            var paths = new List<string>(profile.PluginPaths);
            foreach (var g in catalog.ExclusiveGroups)
            {
                var saved = DevinConfigIO.GetChoice(DevinConfigIO.ReadConfig(), g.Id);
                var sel = DevinConfigWindow.IsValidOption(g, saved)
                    ? saved : DevinConfigWindow.DefaultOption(g);
                if (sel == null) continue;
                foreach (var o in g.Options)
                {
                    if (string.IsNullOrEmpty(o.PluginPath)) continue;
                    if (o.Id == sel && !paths.Contains(o.PluginPath)) paths.Add(o.PluginPath);
                    if (o.Id != sel) paths.Remove(o.PluginPath);
                }
                if (saved == null)
                {
                    DevinConfigIO.WriteChoice(g.Id, sel);
                    log.Add("harness.choices." + g.Id + ": " + sel + " (default)");
                }
            }

            DevinConfigIO.WritePlugins(paths, catalog.RepoUrl);
            var pin = DevinConfigIO.ResolvePluginPin(out var pinSha);
            log.Add("requiredPlugins: " + paths.Count + " записей (" + profile.Label + ")" +
                (pin == DevinConfigIO.PluginPin.GitSha
                    ? ", пин " + pinSha.Substring(0, Math.Min(9, pinSha.Length))
                    : pin == DevinConfigIO.PluginPin.Local
                        ? ", local (embedded-пакет)"
                        : ", без пина"));

            var agentsPath = Path.Combine(DevinConfigIO.ProjectRoot, "AGENTS.md");
            if (!File.Exists(agentsPath))
            {
                DevinConfigIO.UpsertAgentsBlock(
                    "Devin harness активирован. Проектные правила — в разделах ниже.");
                log.Add("AGENTS.md: создан с managed-блоком");
            }
        }

        private static void ApplyUnityMcp(List<string> log)
        {
            var unityDir = DevinConfigIO.FindUnityProjectDir();
            if (unityDir == null)
            {
                log.Add("unity MCP: Unity-проект не найден — сервер не зарегистрирован");
                return;
            }
            DevinConfigIO.WriteUnityMcpServer(unityDir);
            log.Add("unity MCP: записан в .devin/mcp_config.local.json → " + unityDir);
        }
    }
}
