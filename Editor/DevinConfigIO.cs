using System;
using System.Collections.Generic;
using System.IO;
using DevinHarness.EditorTools.Json;
using UnityEngine;

namespace DevinHarness.EditorTools
{
    /// <summary>
    /// Reads/writes Devin project configuration under &lt;project&gt;/.devin/.
    /// Only menu-owned keys are touched; foreign keys are preserved.
    /// </summary>
    public static class DevinConfigIO
    {
        public const string ConfigFileName = "config.json";
        public const string McpLocalFileName = "mcp_config.local.json";
        public const string AgentsBlockBegin = "<!-- devin-harness:begin -->";
        public const string AgentsBlockEnd = "<!-- devin-harness:end -->";
        public const string ManagedPluginKey = "requiredPlugins";
        public const string ManagedMcpServerId = "unity";
        /// <summary>Menu-owned namespace for exclusive group choices: harness.choices.&lt;group&gt; = &lt;option&gt;.</summary>
        public const string HarnessKey = "harness";
        public const string ChoicesKey = "choices";

        /// <summary>Test hook: overrides the resolved project root.</summary>
        public static string ProjectRootOverride { get; set; }

        public static string ProjectRoot
        {
            get
            {
                if (!string.IsNullOrEmpty(ProjectRootOverride)) return ProjectRootOverride;
                return Directory.GetParent(Application.dataPath).FullName;
            }
        }

        public static string DevinDir
        {
            get { return Path.Combine(ProjectRoot, ".devin"); }
        }

        public static string ConfigPath
        {
            get { return Path.Combine(DevinDir, ConfigFileName); }
        }

        public static string McpLocalPath
        {
            get { return Path.Combine(DevinDir, McpLocalFileName); }
        }

        public static bool ConfigExists
        {
            get { return File.Exists(ConfigPath); }
        }

        public static JsonValue ReadConfig()
        {
            if (!File.Exists(ConfigPath)) return JsonValue.NewObject();
            return JsonParser.Parse(File.ReadAllText(ConfigPath));
        }

        /// <summary>Plugin paths currently listed in requiredPlugins (git-subdir entries).</summary>
        public static List<string> GetManagedPluginPaths(JsonValue config)
        {
            var result = new List<string>();
            var plugins = config != null ? config[ManagedPluginKey] : null;
            if (plugins == null || plugins.Type != JsonValue.Kind.Array) return result;
            foreach (var item in plugins.ArrayItems)
            {
                var path = item != null ? item["path"] : null;
                if (path != null && path.Type == JsonValue.Kind.String)
                {
                    result.Add(path.StringValue);
                }
            }
            return result;
        }

        /// <summary>Write requiredPlugins as flat git-subdir entries against repoUrl.</summary>
        public static void WritePlugins(IEnumerable<string> pluginPaths, string repoUrl)
        {
            var config = ReadConfig();
            var arr = JsonValue.NewArray();
            foreach (var p in pluginPaths)
            {
                var entry = JsonValue.NewObject();
                entry.Set("source", JsonValue.FromString("git-subdir"));
                entry.Set("url", JsonValue.FromString(repoUrl));
                entry.Set("path", JsonValue.FromString(p));
                arr.ArrayItems.Add(entry);
            }
            config.Set(ManagedPluginKey, arr);
            WriteFile(ConfigPath, config);
        }

        public const string PermissionsKey = "permissions";
        public static readonly string[] PermissionLists = { "allow", "ask", "deny" };

        /// <summary>Rules currently present in config.permissions.&lt;list&gt;.</summary>
        public static HashSet<string> GetPermissionRules(JsonValue config, string list)
        {
            var result = new HashSet<string>();
            var perms = config != null ? config[PermissionsKey] : null;
            var arr = perms != null ? perms[list] : null;
            if (arr != null && arr.Type == JsonValue.Kind.Array)
            {
                foreach (var item in arr.ArrayItems)
                {
                    if (item != null && item.Type == JsonValue.Kind.String) result.Add(item.StringValue);
                }
            }
            return result;
        }

        /// <summary>
        /// Rewrite managed permission rules: every string from managedUniverse is
        /// removed from allow/ask/deny, then the selected rules are appended.
        /// Rules not declared by the catalog (user-added) are preserved.
        /// </summary>
        public static void WritePermissions(
            IEnumerable<string> allow,
            IEnumerable<string> ask,
            IEnumerable<string> deny,
            ISet<string> managedUniverse)
        {
            var config = ReadConfig();
            var perms = config[PermissionsKey];
            if (perms == null || perms.Type != JsonValue.Kind.Object)
            {
                perms = JsonValue.NewObject();
                config.Set(PermissionsKey, perms);
            }
            SetPermissionList(perms, "allow", allow, managedUniverse);
            SetPermissionList(perms, "ask", ask, managedUniverse);
            SetPermissionList(perms, "deny", deny, managedUniverse);
            if (perms.ObjectItems.Count == 0)
            {
                config.Remove(PermissionsKey);
            }
            WriteFile(ConfigPath, config);
        }

        private static void SetPermissionList(
            JsonValue perms, string key, IEnumerable<string> rules, ISet<string> managedUniverse)
        {
            var existing = perms[key];
            var arr = JsonValue.NewArray();
            var seen = new HashSet<string>();
            if (existing != null && existing.Type == JsonValue.Kind.Array)
            {
                foreach (var item in existing.ArrayItems)
                {
                    if (item == null || item.Type != JsonValue.Kind.String) continue;
                    var s = item.StringValue;
                    if (managedUniverse.Contains(s) || !seen.Add(s)) continue;
                    arr.ArrayItems.Add(JsonValue.FromString(s));
                }
            }
            foreach (var s in rules)
            {
                if (seen.Add(s)) arr.ArrayItems.Add(JsonValue.FromString(s));
            }
            if (arr.ArrayItems.Count == 0) perms.Remove(key);
            else perms.Set(key, arr);
        }

        /// <summary>Currently selected option of an exclusive group (harness.choices.&lt;group&gt;).</summary>
        public static string GetChoice(JsonValue config, string groupId)
        {
            var harness = config != null ? config[HarnessKey] : null;
            var choices = harness != null ? harness[ChoicesKey] : null;
            var v = choices != null ? choices[groupId] : null;
            return v != null && v.Type == JsonValue.Kind.String ? v.StringValue : null;
        }

        /// <summary>Record an exclusive group choice; null/empty option clears it.</summary>
        public static void WriteChoice(string groupId, string optionId)
        {
            var config = ReadConfig();
            var harness = config[HarnessKey];
            if (harness == null || harness.Type != JsonValue.Kind.Object)
            {
                harness = JsonValue.NewObject();
                config.Set(HarnessKey, harness);
            }
            var choices = harness[ChoicesKey];
            if (choices == null || choices.Type != JsonValue.Kind.Object)
            {
                choices = JsonValue.NewObject();
                harness.Set(ChoicesKey, choices);
            }
            if (string.IsNullOrEmpty(optionId))
            {
                choices.Remove(groupId);
                if (choices.ObjectItems.Count == 0) harness.Remove(ChoicesKey);
                if (harness.ObjectItems.Count == 0) config.Remove(HarnessKey);
            }
            else
            {
                choices.Set(groupId, JsonValue.FromString(optionId));
            }
            WriteFile(ConfigPath, config);
        }

        /// <summary>Remove menu-managed keys; delete file when it becomes empty.</summary>
        public static void CleanConfig()
        {
            if (!File.Exists(ConfigPath)) return;
            var config = ReadConfig();
            config.Remove(ManagedPluginKey);
            config.Remove("optionalPlugins");
            config.Remove("forbiddenPlugins");
            config.Remove(HarnessKey);
            if (config.Type == JsonValue.Kind.Object && config.ObjectItems.Count == 0)
            {
                File.Delete(ConfigPath);
            }
            else
            {
                WriteFile(ConfigPath, config);
            }
        }

        public static void WriteUnityMcpServer(string unityProjectPath, string command = "unity")
        {
            Directory.CreateDirectory(DevinDir);
            JsonValue root;
            if (File.Exists(McpLocalPath))
            {
                root = JsonParser.Parse(File.ReadAllText(McpLocalPath));
            }
            else
            {
                root = JsonValue.NewObject();
            }
            var servers = root["mcpServers"];
            if (servers == null || servers.Type != JsonValue.Kind.Object)
            {
                servers = JsonValue.NewObject();
                root.Set("mcpServers", servers);
            }
            var server = JsonValue.NewObject();
            server.Set("command", JsonValue.FromString(command));
            var args = JsonValue.NewArray();
            args.ArrayItems.Add(JsonValue.FromString("mcp"));
            server.Set("args", args);
            var env = JsonValue.NewObject();
            env.Set("UNITY_PROJECT_PATH", JsonValue.FromString(unityProjectPath));
            server.Set("env", env);
            servers.Set(ManagedMcpServerId, server);
            WriteFile(McpLocalPath, root);
        }

        public static void RemoveUnityMcpServer()
        {
            if (!File.Exists(McpLocalPath)) return;
            var root = JsonParser.Parse(File.ReadAllText(McpLocalPath));
            var servers = root["mcpServers"];
            if (servers != null && servers.Type == JsonValue.Kind.Object)
            {
                servers.Remove(ManagedMcpServerId);
                if (servers.ObjectItems.Count == 0)
                {
                    root.Remove("mcpServers");
                }
            }
            if (root.Type == JsonValue.Kind.Object && root.ObjectItems.Count == 0)
            {
                File.Delete(McpLocalPath);
            }
            else
            {
                WriteFile(McpLocalPath, root);
            }
        }

        /// <summary>Insert or replace the managed block inside AGENTS.md.</summary>
        public static void UpsertAgentsBlock(string content)
        {
            var path = Path.Combine(ProjectRoot, "AGENTS.md");
            string existing = File.Exists(path) ? File.ReadAllText(path) : string.Empty;
            var block = AgentsBlockBegin + "\n" + content + "\n" + AgentsBlockEnd;
            int begin = existing.IndexOf(AgentsBlockBegin, StringComparison.Ordinal);
            int end = existing.IndexOf(AgentsBlockEnd, StringComparison.Ordinal);
            string updated;
            if (begin >= 0 && end > begin)
            {
                updated = existing.Substring(0, begin) + block + existing.Substring(end + AgentsBlockEnd.Length);
            }
            else if (existing.Length == 0)
            {
                updated = block + "\n";
            }
            else
            {
                updated = existing.TrimEnd() + "\n\n" + block + "\n";
            }
            File.WriteAllText(path, updated);
        }

        public static void RemoveAgentsBlock()
        {
            var path = Path.Combine(ProjectRoot, "AGENTS.md");
            if (!File.Exists(path)) return;
            var text = File.ReadAllText(path);
            int begin = text.IndexOf(AgentsBlockBegin, StringComparison.Ordinal);
            int end = text.IndexOf(AgentsBlockEnd, StringComparison.Ordinal);
            if (begin < 0 || end <= begin) return;
            var updated = (text.Substring(0, begin) + text.Substring(end + AgentsBlockEnd.Length)).Trim();
            if (updated.Length == 0) File.Delete(path);
            else File.WriteAllText(path, updated + "\n");
        }

        public static void WriteFile(string path, JsonValue value)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            File.WriteAllText(path, value.ToString() + "\n");
        }

        /// <summary>Locate the Unity project dir: root itself or one-level subdirs containing ProjectSettings.</summary>
        public static string FindUnityProjectDir()
        {
            var root = ProjectRoot;
            if (Directory.Exists(Path.Combine(root, "ProjectSettings"))) return root;
            foreach (var dir in Directory.GetDirectories(root))
            {
                if (Directory.Exists(Path.Combine(dir, "ProjectSettings"))) return dir;
            }
            return null;
        }
    }
}
