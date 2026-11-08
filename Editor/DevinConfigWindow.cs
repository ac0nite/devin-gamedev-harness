using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using DevinHarness.EditorTools.Json;

namespace DevinHarness.EditorTools
{
    /// <summary>Catalog model loaded from catalog.json inside the package.</summary>
    public sealed class HarnessCatalog
    {
        public string RepoUrl;
        public readonly List<PluginEntry> Plugins = new List<PluginEntry>();
        public readonly List<PluginEntry> Libraries = new List<PluginEntry>();
        public readonly List<ProfileEntry> Profiles = new List<ProfileEntry>();
        public readonly List<McpEntry> McpServers = new List<McpEntry>();
        public readonly List<PermissionEntry> Permissions = new List<PermissionEntry>();
        public PermissionBaseline PermissionsBaseline;

        public sealed class PluginEntry
        {
            public string Id;
            public string Label;
            public string Description;
            public string PluginPath;
        }

        public sealed class ProfileEntry
        {
            public string Id;
            public string Label;
            public string Description;
            public readonly List<string> PluginPaths = new List<string>();
        }

        public sealed class McpEntry
        {
            public string Id;
            public string Label;
            public string Description;
            public string Command;
            public readonly List<string> Args = new List<string>();
            public string EnvKey;
        }

        /// <summary>Permission-rule lists of one toggleable catalog entry (allow/ask/deny).</summary>
        public sealed class PermissionEntry
        {
            public string Id;
            public string Label;
            public string Description;
            public readonly List<string> Allow = new List<string>();
            public readonly List<string> Ask = new List<string>();
            public readonly List<string> Deny = new List<string>();
            /// <summary>Правила в deny, когда переключатель ВЫКЛЮЧЕН (denyWhenOff в catalog.json).</summary>
            public readonly List<string> DenyOff = new List<string>();
        }

        /// <summary>Always-applied permission floor: read-only allows, destructive denies.</summary>
        public sealed class PermissionBaseline
        {
            public readonly List<string> Allow = new List<string>();
            public readonly List<string> Ask = new List<string>();
            public readonly List<string> Deny = new List<string>();
        }

        public ProfileEntry FindProfile(string id)
        {
            foreach (var p in Profiles)
            {
                if (p.Id == id) return p;
            }
            return null;
        }

        public static HarnessCatalog Load(string packageRoot)
        {
            var path = Path.Combine(packageRoot, "catalog.json");
            if (!File.Exists(path)) return null;
            var root = JsonParser.Parse(File.ReadAllText(path));
            if (root == null || root.Type != JsonValue.Kind.Object) return null;

            var catalog = new HarnessCatalog();
            var url = root["repoUrl"];
            if (url != null) catalog.RepoUrl = url.StringValue;

            var plugins = root["plugins"];
            if (plugins != null && plugins.Type == JsonValue.Kind.Array)
            {
                foreach (var p in plugins.ArrayItems)
                {
                    catalog.Plugins.Add(new PluginEntry
                    {
                        Id = Str(p, "id"),
                        Label = Str(p, "label") ?? Str(p, "id"),
                        Description = Str(p, "description"),
                        PluginPath = Str(p, "pluginPath")
                    });
                }
            }

            var libraries = root["libraries"];
            if (libraries != null && libraries.Type == JsonValue.Kind.Array)
            {
                foreach (var p in libraries.ArrayItems)
                {
                    catalog.Libraries.Add(new PluginEntry
                    {
                        Id = Str(p, "id"),
                        Label = Str(p, "label") ?? Str(p, "id"),
                        Description = Str(p, "description"),
                        PluginPath = Str(p, "pluginPath")
                    });
                }
            }

            var profiles = root["profiles"];
            if (profiles != null && profiles.Type == JsonValue.Kind.Array)
            {
                foreach (var p in profiles.ArrayItems)
                {
                    var entry = new ProfileEntry
                    {
                        Id = Str(p, "id"),
                        Label = Str(p, "label") ?? Str(p, "id"),
                        Description = Str(p, "description")
                    };
                    var paths = p["pluginPaths"];
                    if (paths != null && paths.Type == JsonValue.Kind.Array)
                    {
                        foreach (var pp in paths.ArrayItems)
                        {
                            if (pp.Type == JsonValue.Kind.String) entry.PluginPaths.Add(pp.StringValue);
                        }
                    }
                    catalog.Profiles.Add(entry);
                }
            }

            var mcp = root["mcpServers"];
            if (mcp != null && mcp.Type == JsonValue.Kind.Array)
            {
                foreach (var m in mcp.ArrayItems)
                {
                    var entry = new McpEntry
                    {
                        Id = Str(m, "id"),
                        Label = Str(m, "label") ?? Str(m, "id"),
                        Description = Str(m, "description"),
                        Command = Str(m, "command"),
                        EnvKey = Str(m, "envKey")
                    };
                    var args = m["args"];
                    if (args != null && args.Type == JsonValue.Kind.Array)
                    {
                        foreach (var a in args.ArrayItems)
                        {
                            if (a.Type == JsonValue.Kind.String) entry.Args.Add(a.StringValue);
                        }
                    }
                    catalog.McpServers.Add(entry);
                }
            }

            var baseline = root["permissionsBaseline"];
            if (baseline != null && baseline.Type == JsonValue.Kind.Object)
            {
                var b = new PermissionBaseline();
                FillRules(baseline["allow"], b.Allow);
                FillRules(baseline["ask"], b.Ask);
                FillRules(baseline["deny"], b.Deny);
                catalog.PermissionsBaseline = b;
            }

            var perms = root["permissions"];
            if (perms != null && perms.Type == JsonValue.Kind.Array)
            {
                foreach (var p in perms.ArrayItems)
                {
                    var entry = new PermissionEntry
                    {
                        Id = Str(p, "id"),
                        Label = Str(p, "label") ?? Str(p, "id"),
                        Description = Str(p, "description")
                    };
                    FillRules(p["allow"], entry.Allow);
                    FillRules(p["ask"], entry.Ask);
                    FillRules(p["deny"], entry.Deny);
                    FillRules(p["denyWhenOff"], entry.DenyOff);
                    catalog.Permissions.Add(entry);
                }
            }
            return catalog;
        }

        private static void FillRules(JsonValue arr, List<string> target)
        {
            if (arr == null || arr.Type != JsonValue.Kind.Array) return;
            foreach (var item in arr.ArrayItems)
            {
                if (item != null && item.Type == JsonValue.Kind.String) target.Add(item.StringValue);
            }
        }

        private static string Str(JsonValue obj, string key)
        {
            var v = obj != null ? obj[key] : null;
            return v != null && v.Type == JsonValue.Kind.String ? v.StringValue : null;
        }
    }

    /// <summary>Editor window: pick plugins/profiles and MCP servers for this project.</summary>
    public sealed class DevinConfigWindow : EditorWindow
    {
        private HarnessCatalog _catalog;
        private readonly Dictionary<string, bool> _checked = new Dictionary<string, bool>();
        private readonly Dictionary<string, bool> _mcpChecked = new Dictionary<string, bool>();
        private readonly Dictionary<string, bool> _permChecked = new Dictionary<string, bool>();
        private string _status = string.Empty;
        private Vector2 _scroll;

        public static void ShowWindow()
        {
            var window = GetWindow<DevinConfigWindow>(false, "Devin Harness — Конфигурация", true);
            window.minSize = new Vector2(420, 360);
            window.Reload();
            window.Show();
        }

        private void OnEnable()
        {
            Reload();
        }

        private void Reload()
        {
            _catalog = LoadCatalog();
            _checked.Clear();
            _mcpChecked.Clear();
            _status = string.Empty;
            if (_catalog == null)
            {
                _status = "catalog.json не найден в пакете devin-gamedev-harness.";
                return;
            }

            var config = DevinConfigIO.ReadConfig();
            var active = new HashSet<string>(DevinConfigIO.GetManagedPluginPaths(config));
            foreach (var p in _catalog.Plugins)
            {
                _checked[p.PluginPath] = active.Contains(p.PluginPath);
            }
            foreach (var p in _catalog.Libraries)
            {
                _checked[p.PluginPath] = active.Contains(p.PluginPath);
            }
            var unityDir = DevinConfigIO.FindUnityProjectDir();
            foreach (var m in _catalog.McpServers)
            {
                _mcpChecked[m.Id] = unityDir != null && File.Exists(DevinConfigIO.McpLocalPath) &&
                    File.ReadAllText(DevinConfigIO.McpLocalPath).Contains("\"" + m.Id + "\"");
            }
            _permChecked.Clear();
            var allowSet = DevinConfigIO.GetPermissionRules(config, "allow");
            var askSet = DevinConfigIO.GetPermissionRules(config, "ask");
            var denySet = DevinConfigIO.GetPermissionRules(config, "deny");
            foreach (var p in _catalog.Permissions)
            {
                _permChecked[p.Id] =
                    p.Allow.TrueForAll(allowSet.Contains) &&
                    p.Ask.TrueForAll(askSet.Contains) &&
                    p.Deny.TrueForAll(denySet.Contains);
            }
        }

        public static HarnessCatalog LoadCatalog()
        {
            string root, name;
            return TryGetPackage(out root, out name) ? HarnessCatalog.Load(root) : null;
        }

        /// <summary>FS-путь к пакету и его UPM-имя (для asset path Packages/...).</summary>
        public static bool TryGetPackage(out string root, out string name)
        {
            var pkg = UnityEditor.PackageManager.PackageInfo.FindForAssembly(typeof(DevinConfigWindow).Assembly);
            if (pkg != null)
            {
                root = pkg.resolvedPath;
                name = pkg.name;
                return true;
            }
            name = "com.ac0nite.devin-harness";
            root = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Packages", name));
            return Directory.Exists(root);
        }

        private void OnGUI()
        {
            if (_catalog == null)
            {
                EditorGUILayout.HelpBox(_status, MessageType.Warning);
                if (GUILayout.Button("Повторить")) Reload();
                return;
            }

            _scroll = EditorGUILayout.BeginScrollView(_scroll);

            EditorGUILayout.LabelField("Профили", EditorStyles.boldLabel);
            foreach (var profile in _catalog.Profiles)
            {
                EditorGUILayout.BeginHorizontal();
                EditorGUILayout.LabelField(profile.Label, GUILayout.Width(140));
                EditorGUILayout.LabelField(profile.Description, EditorStyles.miniLabel);
                if (GUILayout.Button("Применить", GUILayout.Width(90)))
                {
                    foreach (var p in _catalog.Plugins)
                    {
                        _checked[p.PluginPath] = profile.PluginPaths.Contains(p.PluginPath);
                    }
                    _status = "Профиль «" + profile.Label + "» применён к чеклисту. Нажмите «Применить к проекту».";
                }
                EditorGUILayout.EndHorizontal();
            }

            EditorGUILayout.Space();
            EditorGUILayout.LabelField("Плагины", EditorStyles.boldLabel);
            foreach (var p in _catalog.Plugins)
            {
                bool value;
                _checked.TryGetValue(p.PluginPath, out value);
                EditorGUILayout.BeginHorizontal();
                var now = EditorGUILayout.ToggleLeft(p.Label, value, GUILayout.Width(200));
                _checked[p.PluginPath] = now;
                EditorGUILayout.LabelField(p.Description ?? string.Empty, EditorStyles.miniLabel);
                if (GUILayout.Button("Открыть", GUILayout.Width(70)))
                {
                    RevealPlugin(p.PluginPath);
                }
                EditorGUILayout.EndHorizontal();
            }

            if (_catalog.Libraries.Count > 0)
            {
                EditorGUILayout.Space();
                EditorGUILayout.LabelField("Библиотеки", EditorStyles.boldLabel);
                foreach (var p in _catalog.Libraries)
                {
                    bool value;
                    _checked.TryGetValue(p.PluginPath, out value);
                    EditorGUILayout.BeginHorizontal();
                    var now = EditorGUILayout.ToggleLeft(p.Label, value, GUILayout.Width(200));
                    _checked[p.PluginPath] = now;
                    EditorGUILayout.LabelField(p.Description ?? string.Empty, EditorStyles.miniLabel);
                    if (GUILayout.Button("Открыть", GUILayout.Width(70)))
                    {
                        RevealPlugin(p.PluginPath);
                    }
                    EditorGUILayout.EndHorizontal();
                }
            }

            EditorGUILayout.Space();
            EditorGUILayout.LabelField("MCP-серверы", EditorStyles.boldLabel);
            var unityDir = DevinConfigIO.FindUnityProjectDir();
            foreach (var m in _catalog.McpServers)
            {
                bool value;
                _mcpChecked.TryGetValue(m.Id, out value);
                EditorGUILayout.BeginHorizontal();
                var now = EditorGUILayout.ToggleLeft(m.Label, value, GUILayout.Width(200));
                _mcpChecked[m.Id] = now;
                EditorGUILayout.LabelField((m.Description ?? string.Empty) +
                    (unityDir == null ? "  (Unity-проект не найден)" : string.Empty),
                    EditorStyles.miniLabel);
                EditorGUILayout.EndHorizontal();
            }

            if (_catalog.Permissions.Count > 0)
            {
                EditorGUILayout.Space();
                EditorGUILayout.LabelField("Git — разрешения", EditorStyles.boldLabel);
                foreach (var p in _catalog.Permissions)
                {
                    bool value;
                    _permChecked.TryGetValue(p.Id, out value);
                    EditorGUILayout.BeginHorizontal();
                    var now = EditorGUILayout.ToggleLeft(p.Label, value, GUILayout.Width(200));
                    _permChecked[p.Id] = now;
                    EditorGUILayout.LabelField(p.Description ?? string.Empty, EditorStyles.miniLabel);
                    EditorGUILayout.EndHorizontal();
                }
            }

            EditorGUILayout.EndScrollView();
            EditorGUILayout.Space();

            if (!string.IsNullOrEmpty(_status))
            {
                EditorGUILayout.HelpBox(_status, MessageType.Info);
            }

            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("Применить к проекту")) Apply();
            if (GUILayout.Button("Сбросить на Default")) ResetToDefault();
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.LabelField("Изменения подхватываются со следующей сессии Devin.", EditorStyles.miniLabel);
        }

        /// <summary>Пингует папку плагина в окне Project; fallback — RevealInFinder.</summary>
        private void RevealPlugin(string pluginPath)
        {
            string root, name;
            if (!TryGetPackage(out root, out name)) return;
            var assetPath = "Packages/" + name + "/" + pluginPath;
            var asset = AssetDatabase.LoadMainAssetAtPath(assetPath);
            if (asset != null)
            {
                Selection.activeObject = asset;
                EditorGUIUtility.PingObject(asset);
                _status = "Плагин открыт в Project: " + assetPath;
            }
            else
            {
                EditorUtility.RevealInFinder(Path.Combine(root, pluginPath));
            }
        }

        private void ResetToDefault()
        {
            var profile = _catalog.FindProfile("default");
            foreach (var p in _catalog.Plugins)
            {
                _checked[p.PluginPath] = profile != null && profile.PluginPaths.Contains(p.PluginPath);
            }
            foreach (var p in _catalog.Libraries)
            {
                _checked[p.PluginPath] = profile != null && profile.PluginPaths.Contains(p.PluginPath);
            }
            foreach (var m in _catalog.McpServers)
            {
                _mcpChecked[m.Id] = true;
            }
            _status = "Сброшено на профиль Default. Нажмите «Применить к проекту».";
        }

        private void Apply()
        {
            var selected = new List<string>();
            foreach (var p in _catalog.Plugins)
            {
                bool on;
                if (_checked.TryGetValue(p.PluginPath, out on) && on) selected.Add(p.PluginPath);
            }
            foreach (var p in _catalog.Libraries)
            {
                bool on;
                if (_checked.TryGetValue(p.PluginPath, out on) && on) selected.Add(p.PluginPath);
            }
            DevinConfigIO.WritePlugins(selected, _catalog.RepoUrl);

            var unityDir = DevinConfigIO.FindUnityProjectDir();
            foreach (var m in _catalog.McpServers)
            {
                bool on;
                _mcpChecked.TryGetValue(m.Id, out on);
                if (on && unityDir != null)
                {
                    DevinConfigIO.WriteUnityMcpServer(unityDir, m.Command);
                }
                else if (!on)
                {
                    DevinConfigIO.RemoveUnityMcpServer();
                }
            }

            var managed = new HashSet<string>();
            var allow = new List<string>();
            var ask = new List<string>();
            var deny = new List<string>();
            var baseline = _catalog.PermissionsBaseline;
            if (baseline != null)
            {
                allow.AddRange(baseline.Allow);
                ask.AddRange(baseline.Ask);
                deny.AddRange(baseline.Deny);
            }
            foreach (var p in _catalog.Permissions)
            {
                foreach (var s in p.Allow) managed.Add(s);
                foreach (var s in p.Ask) managed.Add(s);
                foreach (var s in p.Deny) managed.Add(s);
                foreach (var s in p.DenyOff) managed.Add(s);
                bool on;
                if (!_permChecked.TryGetValue(p.Id, out on)) on = false;
                if (on)
                {
                    allow.AddRange(p.Allow);
                    ask.AddRange(p.Ask);
                    deny.AddRange(p.Deny);
                }
                else
                {
                    deny.AddRange(p.DenyOff);
                }
            }
            foreach (var s in allow) managed.Add(s);
            foreach (var s in ask) managed.Add(s);
            foreach (var s in deny) managed.Add(s);
            DevinConfigIO.WritePermissions(allow, ask, deny, managed);

            _status = "Применено: " + selected.Count + " плагинов.";
        }
    }
}
