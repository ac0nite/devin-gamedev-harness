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

        [MenuItem(Root + "Configure")]
        public static void Configure()
        {
            DevinConfigWindow.ShowWindow();
        }

        [MenuItem(Root + "Open Devin Desktop")]
        public static void OpenDesktop()
        {
            DevinCli.Refresh();
            if (!DevinCli.HasDevin)
            {
                if (!EditorUtility.DisplayDialog("Devin Harness",
                    "devin CLI не найден. Запустить Devin → Update?", "Update", "Отмена"))
                {
                    return;
                }
                Update();
                DevinCli.Refresh();
            }
            if (!DevinCli.OpenDesktop(DevinConfigIO.ProjectRoot))
            {
                EditorUtility.DisplayDialog("Devin Harness", "Не удалось запустить devin.", "OK");
            }
        }

        [MenuItem(Root + "Open Devin Terminal")]
        public static void OpenTerminal()
        {
            DevinCli.Refresh();
            if (!DevinCli.HasDevin)
            {
                EditorUtility.DisplayDialog("Devin Harness",
                    "devin CLI не найден. Сначала выполните Devin → Update.", "OK");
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

        [MenuItem(Root + "Clear Settings")]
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

        [MenuItem(Root + "Update")]
        public static void Update()
        {
            DevinCli.Refresh();
            var lines = new List<string>();

            EnsureDevinCli(lines);
            WarnIfNotAuthed(lines);
            EnsureUnityCli(lines);
            UpdateDevinCli(lines);
            UpdateUnityCli(lines);
            lines.Add("UPM-пакет: обновление через Unity Package Manager (re-resolve).");
            EnsurePipelinePackage(lines);
            EnsureDevinDir(lines);
            EnsureRequiredPlugins(lines);
            EnsureAgentsBlock(lines);
            ApplyUnityMcp(lines);

            EditorUtility.DisplayDialog("Devin Harness — Обновление",
                string.Join("\n", lines) + "\n\nПлагины подхватятся со следующей сессии Devin.",
                "OK");
        }

        private static void UpdateDevinCli(List<string> lines)
        {
            if (!DevinCli.HasDevin)
            {
                lines.Add("devin update: пропущено — CLI не найден");
                return;
            }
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

        private static void UpdateUnityCli(List<string> lines)
        {
            if (!DevinCli.HasUnity)
            {
                lines.Add("unity self-update: пропущено — CLI не найден");
                return;
            }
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
            var existed = Directory.Exists(DevinConfigIO.DevinDir);
            Directory.CreateDirectory(DevinConfigIO.DevinDir);
            log.Add(existed ? ".devin/: присутствует" : ".devin/: создан");
        }

        private static void EnsureRequiredPlugins(List<string> log)
        {
            var catalog = DevinConfigWindow.LoadCatalog();
            if (catalog == null) { log.Add("catalog.json: не найден"); return; }
            var profile = catalog.FindProfile("default");
            if (profile == null) { log.Add("профиль default: не найден в catalog"); return; }

            var paths = EffectiveDefaultPaths(catalog, profile, log);
            var result = DevinConfigIO.UpdatePluginPins(paths, catalog.RepoUrl);
            if (result.Rebuilt)
            {
                var pin = DevinConfigIO.ResolvePluginPin(out var pinSha);
                log.Add("requiredPlugins: " + result.TotalEntries + " записей (" + profile.Label + ")" +
                    (pin == DevinConfigIO.PluginPin.GitSha
                        ? ", пин " + ShortSha(pinSha)
                        : pin == DevinConfigIO.PluginPin.Local
                            ? ", local (embedded-пакет)"
                            : ", без пина"));
            }
            else if (result.Warning != null)
            {
                log.Add("requiredPlugins: " + result.Warning);
            }
            else if (result.Pin == DevinConfigIO.PluginPin.Local)
            {
                log.Add("requiredPlugins: local/embedded-пакет — sha-пин не используется");
            }
            else if (result.HarnessEntries == 0)
            {
                log.Add("requiredPlugins: записей harness не найдено — пины не тронуты");
            }
            else
            {
                var oldText = result.MultipleOldShas
                    ? "разные"
                    : result.OldSha == null ? "без пина" : ShortSha(result.OldSha);
                var pinText = !result.MultipleOldShas && result.OldSha == result.NewSha
                    ? "пин не изменился (" + ShortSha(result.NewSha) + ")"
                    : "пин " + oldText + " → " + ShortSha(result.NewSha);
                log.Add("requiredPlugins: " + pinText +
                    ", переписано записей: " + result.RewrittenEntries);
            }
            var pinUnchanged = !result.Rebuilt &&
                result.Warning == null &&
                result.Pin == DevinConfigIO.PluginPin.GitSha &&
                result.HarnessEntries > 0 &&
                !result.MultipleOldShas &&
                result.OldSha == result.NewSha;
            if (!pinUnchanged) ReportNewDefaultPlugins(catalog, paths, log);
        }

        private static List<string> EffectiveDefaultPaths(
            HarnessCatalog catalog, HarnessCatalog.ProfileEntry profile, List<string> log)
        {
            // Exclusive choices win over profile plugin lists: an option's
            // pluginPath is present exactly when that option is selected.
            var config = DevinConfigIO.ReadConfig();
            var paths = new List<string>(profile.PluginPaths);
            foreach (var g in catalog.ExclusiveGroups)
            {
                var saved = DevinConfigIO.GetChoice(config, g.Id);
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
            return paths;
        }

        private static void ReportNewDefaultPlugins(
            HarnessCatalog catalog, List<string> defaultPaths, List<string> log)
        {
            var configured = DevinConfigIO.GetManagedPluginPaths(DevinConfigIO.ReadConfig());
            var missing = new List<string>();
            foreach (var path in defaultPaths)
            {
                if (!ContainsPluginPath(configured, path)) missing.Add(PluginLabel(catalog, path));
            }
            if (missing.Count > 0)
            {
                log.Add("доступны новые плагины: " + string.Join(", ", missing) +
                    " — включить в Devin → Configure");
            }
        }

        private static bool ContainsPluginPath(List<string> configured, string pluginPath)
        {
            var wanted = pluginPath.Replace('\\', '/');
            foreach (var path in configured)
            {
                var actual = (path ?? string.Empty).Replace('\\', '/');
                if (actual == wanted || actual.EndsWith("/" + wanted, StringComparison.Ordinal))
                {
                    return true;
                }
            }
            return false;
        }

        private static string PluginLabel(HarnessCatalog catalog, string pluginPath)
        {
            foreach (var p in catalog.Plugins)
            {
                if (p.PluginPath == pluginPath) return p.Label;
            }
            foreach (var p in catalog.Libraries)
            {
                if (p.PluginPath == pluginPath) return p.Label;
            }
            return pluginPath;
        }

        private static string ShortSha(string sha)
        {
            return string.IsNullOrEmpty(sha)
                ? "?"
                : sha.Substring(0, Math.Min(9, sha.Length));
        }

        private const string ManagedAgentsContent =
            "Devin harness активирован. Обязательный runtime contract:\n" +
            "- Нетривиальная задача (этап/стори, архитектура/design/GDD/TDD/Core, реверс, реализация, багфикс, рефакторинг, >3–5 файлов) начинается с /process-story:story-loop.\n" +
            "- До первой mutation создаются/обновляются CHECKPOINT.md и .devin/stage-log.md; правка проекта до них — процессный violation.\n" +
            "- Веерные чтения, архитектурная разведка, реверс и проверка фактов обязаны использовать run_subagent/read-only субагента, если инструмент доступен; это явное требование правила проекта.\n" +
            "- Перед done/approval обязателен /process-verify:review-gate с reviewer/plan-reviewer; self-review не засчитывается.\n" +
            "- Перед завершением обновляется .devin/workflow-log.md с фактическими проверками и pending.\n" +
            "- Plan/Ask не отменяют Harness: выполняются все read-only gates, mutations не выполняются, технически недоступные gates явно помечаются pending(<режим/инструмент>).\n" +
            "Проектные правила — в разделах ниже.";

        private static void EnsureAgentsBlock(List<string> log)
        {
            var agentsPath = Path.Combine(DevinConfigIO.ProjectRoot, "AGENTS.md");
            var exists = File.Exists(agentsPath);
            var hadBlock = exists && File.ReadAllText(agentsPath).Contains(DevinConfigIO.AgentsBlockBegin);
            DevinConfigIO.UpsertAgentsBlock(ManagedAgentsContent);
            log.Add(!exists
                ? "AGENTS.md: создан с managed-блоком"
                : hadBlock
                    ? "AGENTS.md: managed-блок обновлён"
                    : "AGENTS.md: добавлен managed-блок");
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
