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
        public const string HooksFileName = "hooks.v1.json";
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

        public static string HooksPath
        {
            get { return Path.Combine(DevinDir, HooksFileName); }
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

        /// <summary>Plugin paths currently listed in requiredPlugins (git-subdir or local entries).</summary>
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

        /// <summary>UPM package id of this harness in manifest/packages-lock.</summary>
        public const string HarnessPackageId = "com.ac0nite.devin-harness";

        /// <summary>
        /// Resolved commit sha of the installed harness package — the `hash` of
        /// its git dependency in Packages/packages-lock.json. Null when the
        /// package is absent, installed from a non-git source, or the stored
        /// hash is not a full 40-char hex commit id.
        /// </summary>
        public static string ReadInstalledHarnessSha()
        {
            var entry = ReadLockEntry();
            if (entry == null || Str(entry, "source") != "git") return null;
            var hash = Str(entry, "hash");
            return hash != null && IsGitSha(hash) ? hash : null;
        }

        /// <summary>
        /// Dependency source of the installed harness package in
        /// packages-lock.json ("git", "embedded", "registry", ...); null when
        /// the lock file is absent, unparseable, or lacks the entry.
        /// </summary>
        public static string InstalledHarnessSource()
        {
            var entry = ReadLockEntry();
            return entry != null ? Str(entry, "source") : null;
        }

        /// <summary>
        /// The packages-lock.json entry for the harness package, or null when
        /// the file is absent, unparseable, or the entry is not an object.
        /// </summary>
        private static JsonValue ReadLockEntry()
        {
            var lockPath = Path.Combine(ProjectRoot, "Packages", "packages-lock.json");
            if (!File.Exists(lockPath)) return null;
            JsonValue root;
            try { root = JsonParser.Parse(File.ReadAllText(lockPath)); }
            catch { return null; }
            var deps = root != null ? root["dependencies"] : null;
            var entry = deps != null && deps.Type == JsonValue.Kind.Object
                ? deps[HarnessPackageId] : null;
            return entry != null && entry.Type == JsonValue.Kind.Object ? entry : null;
        }

        private static bool IsGitSha(string s)
        {
            return System.Text.RegularExpressions.Regex.IsMatch(s, "^[0-9a-fA-F]{40}$");
        }

        private static string Str(JsonValue obj, string key)
        {
            var v = obj != null ? obj[key] : null;
            return v != null && v.Type == JsonValue.Kind.String ? v.StringValue : null;
        }

        /// <summary>
        /// Absolute path to the embedded harness package root
        /// (Packages/com.ac0nite.devin-harness); null when installed from git
        /// or via a file: dependency outside the project — a git install gets
        /// a sha pin instead of a local source.
        /// </summary>
        public static string EmbeddedHarnessRoot()
        {
            var embedded = Path.Combine(ProjectRoot, "Packages", HarnessPackageId);
            return Directory.Exists(embedded) ? embedded : null;
        }

        /// <summary>
        /// How WritePlugins pins plugin sources for the installed package:
        /// GitSha (git-subdir + sha), Local (embedded package folder), or
        /// Unpinned (git-subdir without a sha).
        /// </summary>
        public enum PluginPin { GitSha, Local, Unpinned }

        /// <summary>
        /// Single source of truth for plugin-source pinning: GitSha when the
        /// lock holds a valid git hash, Local when the package is embedded
        /// under Packages/ and is not a git install, else Unpinned. A git
        /// install with an unreadable hash stays git-subdir — never silently
        /// switched to local.
        /// </summary>
        public static PluginPin ResolvePluginPin(out string sha)
        {
            sha = ReadInstalledHarnessSha();
            if (sha != null) return PluginPin.GitSha;
            if (InstalledHarnessSource() != "git" && EmbeddedHarnessRoot() != null)
            {
                return PluginPin.Local;
            }
            return PluginPin.Unpinned;
        }

        /// <summary>
        /// Write requiredPlugins. Git install: git-subdir entries pinned to the
        /// installed package's commit sha — plugin content tracks the package
        /// version instead of a stale HEAD resolution. Embedded install: local
        /// sources linked at the package copy, so edits apply without a fetch.
        /// </summary>
        public static void WritePlugins(IEnumerable<string> pluginPaths, string repoUrl)
        {
            var pin = ResolvePluginPin(out var sha);
            var embedded = pin == PluginPin.Local ? EmbeddedHarnessRoot() : null;
            var config = ReadConfig();
            var arr = JsonValue.NewArray();
            foreach (var p in pluginPaths)
            {
                var entry = JsonValue.NewObject();
                if (embedded != null)
                {
                    entry.Set("source", JsonValue.FromString("local"));
                    entry.Set("path", JsonValue.FromString(
                        Path.Combine(embedded, p)));
                }
                else
                {
                    entry.Set("source", JsonValue.FromString("git-subdir"));
                    entry.Set("url", JsonValue.FromString(repoUrl));
                    entry.Set("path", JsonValue.FromString(p));
                    if (pin == PluginPin.GitSha) entry.Set("sha", JsonValue.FromString(sha));
                }
                arr.ArrayItems.Add(entry);
            }
            config.Set(ManagedPluginKey, arr);
            WriteFile(ConfigPath, config);
        }

        /// <summary>Outcome of an ensure-style requiredPlugins pin update.</summary>
        public sealed class PluginPinUpdateResult
        {
            /// <summary>requiredPlugins was absent/empty and has been rebuilt from the catalog profile.</summary>
            public bool Rebuilt;
            /// <summary>At least two harness entries carried different old sha values.</summary>
            public bool MultipleOldShas;
            /// <summary>First old sha seen on a harness entry; null when entries had no sha.</summary>
            public string OldSha;
            /// <summary>Current installed harness commit sha; null when unavailable.</summary>
            public string NewSha;
            /// <summary>Pin mode resolved from packages-lock and the package location.</summary>
            public PluginPin Pin;
            /// <summary>Entries whose sha field was written during this pass (all entries on rebuild).</summary>
            public int RewrittenEntries;
            /// <summary>git-subdir entries belonging to the harness repository.</summary>
            public int HarnessEntries;
            /// <summary>Total entries currently present in requiredPlugins.</summary>
            public int TotalEntries;
            /// <summary>Human-readable reason pins were not touched; null when pins were updated.</summary>
            public string Warning;
        }

        /// <summary>
        /// Ensure-style requiredPlugins update. An absent or empty list is rebuilt
        /// from the supplied catalog paths (initial provisioning). A non-empty list
        /// keeps its entries, order, urls and paths untouched: only the sha field of
        /// git-subdir entries pointing at the harness repoUrl is moved to the sha of
        /// the installed UPM package. Local entries and foreign repositories are
        /// never modified. When packages-lock.json has no usable git hash, existing
        /// pins are left exactly as they are.
        /// </summary>
        public static PluginPinUpdateResult UpdatePluginPins(
            IEnumerable<string> pluginPaths, string repoUrl)
        {
            var result = new PluginPinUpdateResult();
            var config = ReadConfig();
            var existing = config[ManagedPluginKey];
            var hasEntries = existing != null &&
                existing.Type == JsonValue.Kind.Array && existing.ArrayItems.Count > 0;

            if (!hasEntries)
            {
                var paths = pluginPaths == null
                    ? new List<string>()
                    : new List<string>(pluginPaths);
                WritePlugins(paths, repoUrl);
                result.Rebuilt = true;
                result.TotalEntries = paths.Count;
                result.RewrittenEntries = paths.Count;
                result.Pin = ResolvePluginPin(out var rebuildSha);
                result.NewSha = rebuildSha;
                return result;
            }

            result.TotalEntries = existing.ArrayItems.Count;
            var pin = ResolvePluginPin(out var sha);
            result.Pin = pin;
            result.NewSha = sha;
            if (sha == null)
            {
                if (pin == PluginPin.Local) return result;
                result.Warning = "Packages/packages-lock.json отсутствует, не читается или не содержит корректный git hash — sha-пины не тронуты";
                return result;
            }

            var changed = false;
            foreach (var item in existing.ArrayItems)
            {
                if (item == null || item.Type != JsonValue.Kind.Object) continue;
                var source = Str(item, "source");
                if (source == "local") continue;
                if (source != "git-subdir") continue;
                if (Str(item, "url") != repoUrl) continue;

                result.HarnessEntries++;
                var oldSha = Str(item, "sha");
                if (oldSha != null)
                {
                    if (result.OldSha == null) result.OldSha = oldSha;
                    else if (result.OldSha != oldSha) result.MultipleOldShas = true;
                }
                if (oldSha == sha) continue;
                item.Set("sha", JsonValue.FromString(sha));
                result.RewrittenEntries++;
                changed = true;
            }
            if (changed) WriteFile(ConfigPath, config);
            return result;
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

        /// <summary>
        /// Drop managed permission rules (baseline + catalog entries); rules the
        /// catalog doesn't declare are preserved. No-op without a config file or
        /// when no managed rule is present — never creates the file.
        /// </summary>
        public static void CleanManagedPermissions(ISet<string> managedUniverse)
        {
            if (!File.Exists(ConfigPath) || managedUniverse == null || managedUniverse.Count == 0)
            {
                return;
            }
            var config = ReadConfig();
            var any = false;
            foreach (var list in PermissionLists)
            {
                foreach (var rule in GetPermissionRules(config, list))
                {
                    if (managedUniverse.Contains(rule)) { any = true; break; }
                }
                if (any) break;
            }
            if (!any) return;
            WritePermissions(new string[0], new string[0], new string[0], managedUniverse);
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

        public static void WriteUnityMcpServer(
            string unityProjectPath, string command = "unity",
            IList<string> args = null, string envKey = null,
            IList<string> disabledTools = null)
        {
            var server = JsonValue.NewObject();
            server.Set("command", JsonValue.FromString(command));
            var arr = JsonValue.NewArray();
            foreach (var a in (args != null && args.Count > 0) ? args : new List<string> { "mcp" })
            {
                arr.ArrayItems.Add(JsonValue.FromString(a));
            }
            server.Set("args", arr);
            var env = JsonValue.NewObject();
            env.Set(envKey ?? "UNITY_PROJECT_PATH", JsonValue.FromString(unityProjectPath));
            server.Set("env", env);
            if (disabledTools != null)
            {
                server.Set("disabledTools", StringArray(disabledTools));
            }
            WriteMcpServerEntry(ManagedMcpServerId, server);
        }

        /// <summary>
        /// Write a remote (HTTP) catalog MCP server into mcp_config.local.json.
        /// An existing entry with its own url is preserved: url is machine-local
        /// (Rider MCP port is per-machine), so Apply never clobbers a local
        /// override. Remove the entry (or toggle the server off/on) to reset it
        /// back to the catalog default. force=true overwrites the stored url —
        /// used when the caller probed a different live endpoint. disabledTools
        /// is catalog-managed: a non-null list replaces the stored one on every
        /// call (including a preserved-url call); null clears it — the catalog
        /// no longer defines the key, so a stale list must not survive.
        /// disabledByDefault writes "disabled": true only on first registration
        /// (no stored entry at all): afterwards the flag is user-managed —
        /// `devin mcp enable/disable` owns it and Apply never clobbers it
        /// (foreign keys survive the merge in WriteMcpServerEntry).
        /// </summary>
        public static void WriteUrlMcpServer(
            string id, string url, string transport = null, bool force = false,
            IList<string> disabledTools = null, bool disabledByDefault = false)
        {
            JsonValue root;
            JsonValue servers;
            ReadMcpConfig(out root, out servers);
            var existing = servers != null ? servers[id] : null;
            if (!force && existing != null && existing.Type == JsonValue.Kind.Object &&
                existing["url"] != null && existing["url"].Type == JsonValue.Kind.String)
            {
                // url is a machine-local override and stays; a catalog
                // transport change still merges onto the stored entry.
                var t = transport ?? "http";
                var changed = false;
                var cur = existing["transport"];
                if (cur == null || cur.Type != JsonValue.Kind.String || cur.StringValue != t)
                {
                    existing.Set("transport", JsonValue.FromString(t));
                    changed = true;
                }
                if (disabledTools != null)
                {
                    existing.Set("disabledTools", StringArray(disabledTools));
                    changed = true;
                }
                else if (existing["disabledTools"] != null)
                {
                    existing.Remove("disabledTools");
                    changed = true;
                }
                if (changed) WriteFile(McpLocalPath, root);
                return;
            }
            var server = JsonValue.NewObject();
            server.Set("url", JsonValue.FromString(url));
            server.Set("transport", JsonValue.FromString(transport ?? "http"));
            if (disabledTools != null)
            {
                server.Set("disabledTools", StringArray(disabledTools));
            }
            if (disabledByDefault && existing == null)
            {
                server.Set("disabled", JsonValue.FromBool(true));
            }
            WriteMcpServerEntry(id, server);
        }

        /// <summary>true when the stored entry carries "disabled": true; false otherwise or when absent.</summary>
        public static bool GetMcpServerDisabled(string id)
        {
            if (!File.Exists(McpLocalPath)) return false;
            JsonValue root;
            try { root = JsonParser.Parse(File.ReadAllText(McpLocalPath)); }
            catch { return false; }
            var s = root["mcpServers"];
            var e = s != null && s.Type == JsonValue.Kind.Object ? s[id] : null;
            var d = e != null && e.Type == JsonValue.Kind.Object ? e["disabled"] : null;
            return d != null && d.Type == JsonValue.Kind.Bool && d.BoolValue;
        }

        private static JsonValue StringArray(IEnumerable<string> items)
        {
            var arr = JsonValue.NewArray();
            if (items == null) return arr;
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (var s in items)
            {
                if (string.IsNullOrEmpty(s) || !seen.Add(s)) continue;
                arr.ArrayItems.Add(JsonValue.FromString(s));
            }
            return arr;
        }

        /// <summary>url currently stored for a server in mcp_config.local.json; null when absent.</summary>
        public static string GetMcpServerUrl(string id)
        {
            if (!File.Exists(McpLocalPath)) return null;
            JsonValue root;
            try { root = JsonParser.Parse(File.ReadAllText(McpLocalPath)); }
            catch { return null; }
            var s = root["mcpServers"];
            var e = s != null && s.Type == JsonValue.Kind.Object ? s[id] : null;
            var u = e != null && e.Type == JsonValue.Kind.Object ? e["url"] : null;
            return u != null && u.Type == JsonValue.Kind.String ? u.StringValue : null;
        }

        /// <summary>JetBrains config root override for tests; null = platform default.</summary>
        public static string JetBrainsConfigRoot { get; set; }

        /// <summary>
        /// POST an MCP initialize to url; returns result.serverInfo.name on
        /// success, null on any failure (unreachable, not MCP, timeout, or —
        /// when expectedNameSubstring is set — an unexpected server identity).
        /// </summary>
        public static string ProbeMcpServerName(
            string url, int timeoutMs = 1500, string expectedNameSubstring = null)
        {
            try
            {
                using (var http = new System.Net.Http.HttpClient())
                {
                    http.Timeout = TimeSpan.FromMilliseconds(timeoutMs);
                    var req = new System.Net.Http.HttpRequestMessage(System.Net.Http.HttpMethod.Post, url);
                    req.Headers.TryAddWithoutValidation("Accept", "application/json, text/event-stream");
                    req.Content = new System.Net.Http.StringContent(
                        "{\"jsonrpc\":\"2.0\",\"id\":0,\"method\":\"initialize\",\"params\":{\"protocolVersion\":\"2025-03-26\",\"capabilities\":{},\"clientInfo\":{\"name\":\"devin-harness\",\"version\":\"1\"}}}",
                        System.Text.Encoding.UTF8, "application/json");
                    using (var resp = http.SendAsync(req).GetAwaiter().GetResult())
                    {
                        if (!resp.IsSuccessStatusCode) return null;
                        var body = resp.Content.ReadAsStringAsync().GetAwaiter().GetResult();
                        var payload = body;
                        var sb = new System.Text.StringBuilder();
                        foreach (var line in body.Split('\n'))
                        {
                            if (line.StartsWith("data:")) sb.Append(line.Substring(5).Trim());
                        }
                        if (sb.Length > 0) payload = sb.ToString();
                        var v = JsonParser.Parse(payload);
                        var info = v != null && v["result"] != null ? v["result"]["serverInfo"] : null;
                        var name = info != null ? info["name"] : null;
                        if (name == null || name.Type != JsonValue.Kind.String) return null;
                        if (expectedNameSubstring != null &&
                            name.StringValue.IndexOf(expectedNameSubstring,
                                StringComparison.OrdinalIgnoreCase) < 0)
                        {
                            return null;
                        }
                        return name.StringValue;
                    }
                }
            }
            catch { return null; }
        }

        /// <summary>
        /// Rider MCP url candidates, best first: every mcpServerPort persisted in
        /// Rider*/options/mcpServer.xml (newest Rider version first), then the
        /// product-derived default (BASE 64342 + Rider offset 140 = 64482).
        /// </summary>
        public static List<string> RiderMcpUrlCandidates()
        {
            var urls = new List<string>();
            var root = JetBrainsConfigRoot ?? DefaultJetBrainsRoot();
            if (Directory.Exists(root))
            {
                foreach (var dir in RiderDirsDesc(root))
                {
                    var port = ReadMcpOption(Path.Combine(dir, "options", "mcpServer.xml"), "mcpServerPort");
                    int n;
                    if (port == null || !int.TryParse(port, out n) || n < 1 || n > 65535) continue;
                    var u = "http://127.0.0.1:" + n + "/stream";
                    if (!urls.Contains(u)) urls.Add(u);
                }
            }
            var def = "http://127.0.0.1:64482/stream";
            if (!urls.Contains(def)) urls.Add(def);
            return urls;
        }

        /// <summary>
        /// enableMcpServer flag from the newest Rider*/options/mcpServer.xml;
        /// null when no settings file exists (Rider never configured MCP).
        /// </summary>
        public static bool? RiderMcpEnabled()
        {
            var root = JetBrainsConfigRoot ?? DefaultJetBrainsRoot();
            if (!Directory.Exists(root)) return null;
            foreach (var dir in RiderDirsDesc(root))
            {
                var v = ReadMcpOption(Path.Combine(dir, "options", "mcpServer.xml"), "enableMcpServer");
                if (v != null) return string.Equals(v, "true", StringComparison.OrdinalIgnoreCase);
            }
            return null;
        }

        /// <summary>Rider* config dirs, newest version first (numeric version sort).</summary>
        private static string[] RiderDirsDesc(string root)
        {
            var dirs = Directory.GetDirectories(root, "Rider*");
            Array.Sort(dirs, delegate (string a, string b)
            {
                return CompareVersions(RiderVersionOf(b), RiderVersionOf(a));
            });
            return dirs;
        }

        private static int[] RiderVersionOf(string dir)
        {
            var name = Path.GetFileName(dir);
            var m = System.Text.RegularExpressions.Regex.Match(name ?? string.Empty, @"Rider(\d+(?:\.\d+)*)");
            if (!m.Success) return new int[0];
            var parts = m.Groups[1].Value.Split('.');
            var nums = new int[parts.Length];
            for (int i = 0; i < parts.Length; i++)
            {
                int.TryParse(parts[i], out nums[i]);
            }
            return nums;
        }

        private static int CompareVersions(int[] a, int[] b)
        {
            for (int i = 0; i < a.Length && i < b.Length; i++)
            {
                if (a[i] != b[i]) return a[i].CompareTo(b[i]);
            }
            return a.Length.CompareTo(b.Length);
        }

        private static string DefaultJetBrainsRoot()
        {
            var home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            if (Application.platform == RuntimePlatform.OSXEditor)
            {
                return Path.Combine(home, "Library", "Application Support", "JetBrains");
            }
            if (Application.platform == RuntimePlatform.WindowsEditor)
            {
                return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "JetBrains");
            }
            return Path.Combine(home, ".config", "JetBrains");
        }

        private static string ReadMcpOption(string xmlPath, string option)
        {
            if (!File.Exists(xmlPath)) return null;
            try
            {
                var doc = System.Xml.Linq.XDocument.Load(xmlPath);
                foreach (var el in doc.Descendants("option"))
                {
                    var name = el.Attribute("name");
                    if (name != null && name.Value == option)
                    {
                        var value = el.Attribute("value");
                        return value != null ? value.Value : null;
                    }
                }
                return null;
            }
            catch { return null; }
        }

        public static void RemoveMcpServer(string id)
        {
            if (!File.Exists(McpLocalPath)) return;
            var root = JsonParser.Parse(File.ReadAllText(McpLocalPath));
            var servers = root["mcpServers"];
            if (servers != null && servers.Type == JsonValue.Kind.Object)
            {
                servers.Remove(id);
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

        private static void WriteMcpServerEntry(string id, JsonValue server)
        {
            JsonValue root;
            JsonValue servers;
            ReadMcpConfig(out root, out servers);
            var existing = servers[id];
            if (existing != null && existing.Type == JsonValue.Kind.Object)
            {
                // Merge onto the stored object: foreign fields the menu does
                // not manage (disabled, user keys) survive. disabledTools is
                // catalog-managed — WriteUrl/WriteUnityMcpServer overwrite it
                // when they supply the key and clear it when they don't.
                if (server["disabledTools"] == null)
                {
                    existing.Remove("disabledTools");
                }
                foreach (var kv in server.ObjectItems)
                {
                    existing.Set(kv.Key, kv.Value);
                }
                server = existing;
            }
            servers.Set(id, server);
            WriteFile(McpLocalPath, root);
        }

        private static void ReadMcpConfig(out JsonValue root, out JsonValue servers)
        {
            Directory.CreateDirectory(DevinDir);
            root = JsonValue.NewObject();
            if (File.Exists(McpLocalPath))
            {
                try { root = JsonParser.Parse(File.ReadAllText(McpLocalPath)); }
                catch { root = JsonValue.NewObject(); }
            }
            if (root.Type != JsonValue.Kind.Object) root = JsonValue.NewObject();
            servers = root["mcpServers"];
            if (servers == null || servers.Type != JsonValue.Kind.Object)
            {
                servers = JsonValue.NewObject();
                root.Set("mcpServers", servers);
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

        /// <summary>
        /// Find plugin artifacts materialized into .devin/ by the plugin loader:
        /// skills/, agents/ and rules/ entries byte-identical to a file under a
        /// known plugin dir, plus hooks.v1.json when it still references plugin
        /// dirs. Returns absolute paths; entries a user edited differ in content
        /// and are not reported.
        /// </summary>
        public static List<string> FindMaterializedArtifacts(IList<string> pluginDirs)
        {
            var found = new List<string>();
            if (!Directory.Exists(DevinDir)) return found;
            CollectIdentical(Path.Combine(DevinDir, "skills"), pluginDirs, "skills", "SKILL.md", found);
            CollectIdentical(Path.Combine(DevinDir, "agents"), pluginDirs, "agents", "AGENT.md", found);
            CollectIdenticalRules(Path.Combine(DevinDir, "rules"), pluginDirs, found);
            if (HooksReferencePluginDirs(pluginDirs)) found.Add(HooksPath);
            return found;
        }

        /// <summary>Delete paths reported by FindMaterializedArtifacts (files, dirs, or symlinks).</summary>
        public static void RemoveMaterializedArtifacts(IEnumerable<string> paths)
        {
            foreach (var path in paths)
            {
                try
                {
                    if (path == HooksPath) continue; // handled by CleanPluginHooks
                    var attr = File.GetAttributes(path);
                    if ((attr & FileAttributes.Directory) != 0 &&
                        (attr & FileAttributes.ReparsePoint) == 0)
                    {
                        Directory.Delete(path, true);
                    }
                    else
                    {
                        File.Delete(path); // files and symlinks (unlink, target untouched)
                    }
                }
                catch { }
            }
        }

        /// <summary>True when hooks.v1.json holds a command pointing into a plugin dir.</summary>
        public static bool HooksReferencePluginDirs(IList<string> pluginDirs)
        {
            if (!File.Exists(HooksPath) || pluginDirs == null) return false;
            JsonValue root;
            try { root = JsonParser.Parse(File.ReadAllText(HooksPath)); }
            catch { return false; }
            var found = false;
            CollectHookCommands(root, delegate (string command)
            {
                if (ReferencesPluginDir(command, pluginDirs)) found = true;
            });
            return found;
        }

        /// <summary>
        /// Remove hooks.v1.json commands pointing into plugin dirs, drop emptied
        /// groups/events, delete the file when nothing remains. Foreign hooks
        /// are preserved. Returns true when the file changed.
        /// </summary>
        public static bool CleanPluginHooks(IList<string> pluginDirs)
        {
            if (!File.Exists(HooksPath) || pluginDirs == null || pluginDirs.Count == 0) return false;
            JsonValue root;
            try { root = JsonParser.Parse(File.ReadAllText(HooksPath)); }
            catch { return false; }
            if (root == null || root.Type != JsonValue.Kind.Object) return false;

            var changed = false;
            for (int e = root.ObjectItems.Count - 1; e >= 0; e--)
            {
                var groups = root.ObjectItems[e].Value;
                if (groups == null || groups.Type != JsonValue.Kind.Array) continue;
                for (int g = groups.ArrayItems.Count - 1; g >= 0; g--)
                {
                    var hooks = groups.ArrayItems[g] != null ? groups.ArrayItems[g]["hooks"] : null;
                    if (hooks == null || hooks.Type != JsonValue.Kind.Array) continue;
                    for (int h = hooks.ArrayItems.Count - 1; h >= 0; h--)
                    {
                        var cmd = hooks.ArrayItems[h] != null ? hooks.ArrayItems[h]["command"] : null;
                        if (cmd != null && cmd.Type == JsonValue.Kind.String &&
                            ReferencesPluginDir(cmd.StringValue, pluginDirs))
                        {
                            hooks.ArrayItems.RemoveAt(h);
                            changed = true;
                        }
                    }
                    if (hooks.ArrayItems.Count == 0) groups.ArrayItems.RemoveAt(g);
                }
                if (groups.ArrayItems.Count == 0) root.ObjectItems.RemoveAt(e);
            }
            if (!changed) return false;
            if (root.ObjectItems.Count == 0) File.Delete(HooksPath);
            else WriteFile(HooksPath, root);
            return true;
        }

        /// <summary>
        /// Delete .DS_Store files under .devin, drop dirs left empty, then .devin
        /// itself when nothing remains.
        /// </summary>
        public static void PruneDevinDir()
        {
            if (!Directory.Exists(DevinDir)) return;
            foreach (var f in Directory.GetFiles(DevinDir, ".DS_Store", SearchOption.AllDirectories))
            {
                try { File.Delete(f); } catch { }
            }
            var dirs = Directory.GetDirectories(DevinDir, "*", SearchOption.AllDirectories);
            Array.Sort(dirs, delegate (string a, string b) { return b.Length - a.Length; });
            foreach (var dir in dirs) TryDeleteIfEmpty(dir);
            TryDeleteIfEmpty(DevinDir);
        }

        private static void CollectIdentical(
            string devinSub, IList<string> pluginDirs, string pluginSub, string marker, List<string> found)
        {
            if (!Directory.Exists(devinSub)) return;
            foreach (var entry in Directory.GetFileSystemEntries(devinSub))
            {
                var name = Path.GetFileName(entry);
                if (name == ".DS_Store") continue;
                var isDir = Directory.Exists(entry);
                var candidate = isDir ? Path.Combine(entry, marker) : entry;
                if (!File.Exists(candidate)) continue;
                foreach (var pluginDir in pluginDirs)
                {
                    var source = isDir
                        ? Path.Combine(pluginDir, pluginSub, name, marker)
                        : Path.Combine(pluginDir, pluginSub, name);
                    if (File.Exists(source) && SameBytes(candidate, source))
                    {
                        found.Add(entry);
                        break;
                    }
                }
            }
        }

        private static void CollectIdenticalRules(string rulesDir, IList<string> pluginDirs, List<string> found)
        {
            if (!Directory.Exists(rulesDir)) return;
            foreach (var file in Directory.GetFiles(rulesDir))
            {
                var name = Path.GetFileName(file);
                if (name == ".DS_Store") continue;
                foreach (var pluginDir in pluginDirs)
                {
                    var agents = Path.Combine(pluginDir, "AGENTS.md");
                    var ruled = Path.Combine(pluginDir, "rules", name);
                    if ((File.Exists(agents) && SameBytes(file, agents)) ||
                        (File.Exists(ruled) && SameBytes(file, ruled)))
                    {
                        found.Add(file);
                        break;
                    }
                }
            }
        }

        private static void CollectHookCommands(JsonValue node, Action<string> visit)
        {
            if (node == null) return;
            if (node.Type == JsonValue.Kind.Object)
            {
                var cmd = node["command"];
                if (cmd != null && cmd.Type == JsonValue.Kind.String) visit(cmd.StringValue);
                foreach (var kv in node.ObjectItems) CollectHookCommands(kv.Value, visit);
            }
            else if (node.Type == JsonValue.Kind.Array)
            {
                foreach (var item in node.ArrayItems) CollectHookCommands(item, visit);
            }
        }

        private static bool ReferencesPluginDir(string command, IList<string> pluginDirs)
        {
            if (string.IsNullOrEmpty(command)) return false;
            foreach (var dir in pluginDirs)
            {
                if (!string.IsNullOrEmpty(dir) &&
                    command.IndexOf(dir, StringComparison.Ordinal) >= 0)
                {
                    return true;
                }
            }
            return false;
        }

        private static bool SameBytes(string a, string b)
        {
            var fa = new FileInfo(a);
            var fb = new FileInfo(b);
            if (fa.Length != fb.Length) return false;
            var ba = File.ReadAllBytes(a);
            var bb = File.ReadAllBytes(b);
            for (int i = 0; i < ba.Length; i++)
            {
                if (ba[i] != bb[i]) return false;
            }
            return true;
        }

        private static void TryDeleteIfEmpty(string dir)
        {
            try
            {
                if (Directory.Exists(dir) && Directory.GetFileSystemEntries(dir).Length == 0)
                {
                    Directory.Delete(dir);
                }
            }
            catch { }
        }

        public static void WriteFile(string path, JsonValue value)
        {
            var dir = Path.GetDirectoryName(path);
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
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
