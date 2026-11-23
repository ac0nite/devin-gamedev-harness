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
        public readonly List<ExclusiveGroup> ExclusiveGroups = new List<ExclusiveGroup>();
        public PermissionBaseline PermissionsBaseline;

        public sealed class PluginEntry
        {
            public string Id;
            public string Label;
            public string Description;
            public string PluginPath;
            /// <summary>owner/repo апстрима для freshness-проверок (catalog: upstream).</summary>
            public string Upstream;
            /// <summary>Пин версии внешнего артефакта вида "vX.Y.Z" (catalog: pinnedVersion).</summary>
            public string PinnedVersion;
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
            /// <summary>Имя env-переменной, в которую пишется путь к Unity-проекту (stdio-серверы).</summary>
            public string EnvKey;
            /// <summary>URL эндпоинта (HTTP-серверы); при заданном url command/args игнорируются.</summary>
            public string Url;
            /// <summary>"http" (Streamable HTTP) или "sse"; дефолт — "http".</summary>
            public string Transport;
            /// <summary>Инструменты сервера, скрываемые от агента (catalog-поле disabledTools); null — ключ не задан, запись снимает хранимое поле.</summary>
            public List<string> DisabledTools;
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

        /// <summary>Mutually exclusive option set; selecting one option cancels the others.</summary>
        public sealed class ExclusiveGroup
        {
            public string Id;
            public string Label;
            public string Description;
            public string Default;
            public readonly List<ChoiceOption> Options = new List<ChoiceOption>();
        }

        /// <summary>One option of an exclusive group; may toggle a catalog pluginPath.</summary>
        public sealed class ChoiceOption
        {
            public string Id;
            public string Label;
            public string Description;
            /// <summary>Optional plugins/* path force-checked when this option is selected.</summary>
            public string PluginPath;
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
                        PluginPath = Str(p, "pluginPath"),
                        Upstream = Str(p, "upstream"),
                        PinnedVersion = Str(p, "pinnedVersion")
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
                        EnvKey = Str(m, "envKey"),
                        Url = Str(m, "url"),
                        Transport = Str(m, "transport")
                    };
                    var args = m["args"];
                    if (args != null && args.Type == JsonValue.Kind.Array)
                    {
                        foreach (var a in args.ArrayItems)
                        {
                            if (a.Type == JsonValue.Kind.String) entry.Args.Add(a.StringValue);
                        }
                    }
                    var dt = m["disabledTools"];
                    if (dt != null && dt.Type == JsonValue.Kind.Array)
                    {
                        entry.DisabledTools = new List<string>();
                        foreach (var t in dt.ArrayItems)
                        {
                            if (t.Type == JsonValue.Kind.String) entry.DisabledTools.Add(t.StringValue);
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

            var groups = root["exclusiveGroups"];
            if (groups != null && groups.Type == JsonValue.Kind.Array)
            {
                foreach (var g in groups.ArrayItems)
                {
                    var group = new ExclusiveGroup
                    {
                        Id = Str(g, "id"),
                        Label = Str(g, "label") ?? Str(g, "id"),
                        Description = Str(g, "description"),
                        Default = Str(g, "default")
                    };
                    var options = g["options"];
                    if (options != null && options.Type == JsonValue.Kind.Array)
                    {
                        foreach (var o in options.ArrayItems)
                        {
                            group.Options.Add(new ChoiceOption
                            {
                                Id = Str(o, "id"),
                                Label = Str(o, "label") ?? Str(o, "id"),
                                Description = Str(o, "description"),
                                PluginPath = Str(o, "pluginPath")
                            });
                        }
                    }
                    catalog.ExclusiveGroups.Add(group);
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
        private readonly Dictionary<string, string> _choiceSelected = new Dictionary<string, string>();
        private string _status = string.Empty;
        private Vector2 _scroll;
        private bool _rtkChecked;
        private string _rtkPath;
        private string _rtkVersion;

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
            var mcpLocalExists = File.Exists(DevinConfigIO.McpLocalPath);
            var mcpLocal = mcpLocalExists ? File.ReadAllText(DevinConfigIO.McpLocalPath) : null;
            foreach (var m in _catalog.McpServers)
            {
                _mcpChecked[m.Id] = mcpLocal != null && mcpLocal.Contains("\"" + m.Id + "\"");
            }
            _choiceSelected.Clear();
            foreach (var g in _catalog.ExclusiveGroups)
            {
                var saved = DevinConfigIO.GetChoice(config, g.Id);
                _choiceSelected[g.Id] = IsValidOption(g, saved) ? saved : DefaultOption(g);
            }
            _permChecked.Clear();
            RefreshRtkStatus();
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

        /// <summary>Разовый поиск установленного rtk — процессы не гоняем на каждый OnGUI.</summary>
        private void RefreshRtkStatus()
        {
            _rtkChecked = true;
            _rtkPath = DevinRtk.FindBinary();
            _rtkVersion = _rtkPath != null ? DevinRtk.InstalledVersion(_rtkPath) : null;
        }

        internal static bool IsValidOption(HarnessCatalog.ExclusiveGroup g, string id)
        {
            if (id == null) return false;
            foreach (var o in g.Options)
            {
                if (o.Id == id) return true;
            }
            return false;
        }

        internal static string DefaultOption(HarnessCatalog.ExclusiveGroup g)
        {
            if (g.Options.Count == 0) return null;
            foreach (var o in g.Options)
            {
                if (o.Id == g.Default) return o.Id;
            }
            return g.Options[0].Id;
        }

        public static HarnessCatalog LoadCatalog()
        {
            string root, name;
            return TryGetPackage(out root, out name) ? HarnessCatalog.Load(root) : null;
        }

        /// <summary>Absolute dirs of every catalog plugin under the package root.</summary>
        internal static List<string> KnownPluginDirs()
        {
            var dirs = new List<string>();
            var catalog = LoadCatalog();
            string root, name;
            if (catalog == null || !TryGetPackage(out root, out name)) return dirs;
            var paths = new List<string>();
            foreach (var p in catalog.Plugins) paths.Add(p.PluginPath);
            foreach (var p in catalog.Libraries) paths.Add(p.PluginPath);
            foreach (var g in catalog.ExclusiveGroups)
            {
                foreach (var o in g.Options)
                {
                    if (!string.IsNullOrEmpty(o.PluginPath)) paths.Add(o.PluginPath);
                }
            }
            foreach (var p in paths)
            {
                var dir = Path.GetFullPath(Path.Combine(root, p));
                if (Directory.Exists(dir) && !dirs.Contains(dir)) dirs.Add(dir);
            }
            return dirs;
        }

        /// <summary>Every permission rule the catalog can manage (baseline + every entry).</summary>
        internal static HashSet<string> ManagedPermissionUniverse()
        {
            var managed = new HashSet<string>();
            var catalog = LoadCatalog();
            if (catalog == null) return managed;
            var baseline = catalog.PermissionsBaseline;
            if (baseline != null)
            {
                foreach (var s in baseline.Allow) managed.Add(s);
                foreach (var s in baseline.Ask) managed.Add(s);
                foreach (var s in baseline.Deny) managed.Add(s);
            }
            foreach (var p in catalog.Permissions)
            {
                foreach (var s in p.Allow) managed.Add(s);
                foreach (var s in p.Ask) managed.Add(s);
                foreach (var s in p.Deny) managed.Add(s);
                foreach (var s in p.DenyOff) managed.Add(s);
            }
            return managed;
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
                if (p.Id == DevinRtk.PluginId && _rtkChecked)
                {
                    EditorGUILayout.BeginHorizontal();
                    GUILayout.Space(20);
                    if (_rtkPath != null)
                    {
                        var note = _rtkVersion != null
                            ? "rtk " + _rtkVersion + " — " + _rtkPath
                            : "rtk найден, но --version не сработал — " + _rtkPath;
                        if (!string.IsNullOrEmpty(p.PinnedVersion) &&
                            !string.IsNullOrEmpty(_rtkVersion) &&
                            DevinRtk.CompareVersions(_rtkVersion, p.PinnedVersion) < 0)
                        {
                            note += "  (доступно обновление до " + p.PinnedVersion + ")";
                        }
                        EditorGUILayout.LabelField(note, EditorStyles.miniLabel);
                        if (RtkInInstallDir(_rtkPath) &&
                            GUILayout.Button("Удалить rtk", GUILayout.Width(100)))
                        {
                            RemoveRtk();
                        }
                    }
                    else
                    {
                        EditorGUILayout.LabelField("rtk не найден — установится при «Применить» (вкл. плагин)",
                            EditorStyles.miniLabel);
                    }
                    EditorGUILayout.EndHorizontal();
                }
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
                    (unityDir == null && m.EnvKey != null ? "  (Unity-проект не найден)" : string.Empty),
                    EditorStyles.miniLabel);
                EditorGUILayout.EndHorizontal();
            }

            if (_catalog.ExclusiveGroups.Count > 0)
            {
                EditorGUILayout.Space();
                EditorGUILayout.LabelField("Варианты — один из", EditorStyles.boldLabel);
                foreach (var g in _catalog.ExclusiveGroups)
                {
                    if (!string.IsNullOrEmpty(g.Description))
                    {
                        EditorGUILayout.LabelField(g.Label + ": " + g.Description, EditorStyles.miniLabel);
                    }
                    foreach (var o in g.Options)
                    {
                        string sel;
                        _choiceSelected.TryGetValue(g.Id, out sel);
                        EditorGUILayout.BeginHorizontal();
                        if (EditorGUILayout.ToggleLeft(o.Label, sel == o.Id, GUILayout.Width(200)))
                        {
                            _choiceSelected[g.Id] = o.Id;
                        }
                        EditorGUILayout.LabelField(o.Description ?? string.Empty, EditorStyles.miniLabel);
                        EditorGUILayout.EndHorizontal();
                    }
                }
            }

            if (_catalog.Permissions.Count > 0)
            {
                EditorGUILayout.Space();
                EditorGUILayout.LabelField("Разрешения", EditorStyles.boldLabel);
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
                bool riderPluginOn, riderServerOn, riderPermOn;
                _checked.TryGetValue("plugins/ide-rider", out riderPluginOn);
                _mcpChecked.TryGetValue("rider", out riderServerOn);
                _permChecked.TryGetValue("rider-mcp", out riderPermOn);
                if ((riderPluginOn || riderServerOn) && !riderPermOn)
                {
                    EditorGUILayout.HelpBox(
                        "Rider включён (плагин/MCP-сервер), но разрешение «Rider MCP: инструменты IDE» выключено — " +
                        "mcp__rider__* попадут в deny и сессия будет работать через grep вместо навигации IDE.",
                        MessageType.Warning);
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
            foreach (var g in _catalog.ExclusiveGroups)
            {
                _choiceSelected[g.Id] = DefaultOption(g);
            }
            _status = "Сброшено на профиль Default. Нажмите «Применить к проекту».";
        }

        private void Apply()
        {
            // Exclusive choices win over manual plugin checkboxes: an option's
            // pluginPath is force-checked exactly when that option is selected.
            foreach (var g in _catalog.ExclusiveGroups)
            {
                string sel;
                if (!_choiceSelected.TryGetValue(g.Id, out sel)) continue;
                foreach (var o in g.Options)
                {
                    if (!string.IsNullOrEmpty(o.PluginPath))
                    {
                        _checked[o.PluginPath] = o.Id == sel;
                    }
                }
                DevinConfigIO.WriteChoice(g.Id, sel);
            }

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
            var pin = DevinConfigIO.ResolvePluginPin(out var pinSha);

            var rtkNote = EnsureRtkIfEnabled();

            var unityDir = DevinConfigIO.FindUnityProjectDir();
            var mcpNotes = new List<string>();
            foreach (var m in _catalog.McpServers)
            {
                bool on;
                _mcpChecked.TryGetValue(m.Id, out on);
                if (!on)
                {
                    DevinConfigIO.RemoveMcpServer(m.Id);
                }
                else if (!string.IsNullOrEmpty(m.Url))
                {
                    // Port is machine-local: probe the stored url, then
                    // discovered candidates, then the catalog default; the
                    // first live endpoint wins and heals a stale port.
                    var urls = new List<string>();
                    var existing = DevinConfigIO.GetMcpServerUrl(m.Id);
                    if (!string.IsNullOrEmpty(existing)) urls.Add(existing);
                    if (m.Id == "rider")
                    {
                        foreach (var u in DevinConfigIO.RiderMcpUrlCandidates())
                        {
                            if (!urls.Contains(u)) urls.Add(u);
                        }
                    }
                    if (!urls.Contains(m.Url)) urls.Add(m.Url);
                    var expected = m.Id == "rider" ? "Rider" : null;
                    string alive = null, serverName = null;
                    foreach (var u in urls)
                    {
                        var n = DevinConfigIO.ProbeMcpServerName(u, 400, expected);
                        if (n != null) { alive = u; serverName = n; break; }
                    }
                    var chosen = alive ?? existing ?? m.Url;
                    DevinConfigIO.WriteUrlMcpServer(m.Id, chosen, m.Transport,
                        force: alive != null, disabledTools: m.DisabledTools);
                    string note;
                    if (alive != null)
                    {
                        note = m.Id + ": " + serverName + " отвечает на " + alive;
                    }
                    else
                    {
                        note = m.Id + ": endpoint не отвечает — " +
                            (existing != null
                                ? "сохранён существующий " + existing
                                : "записан дефолт " + chosen);
                        if (m.Id == "rider")
                        {
                            note += "; проверьте, что Rider запущен и MCP включён (Settings → AI → MCP Server)" +
                                (DevinConfigIO.RiderMcpEnabled() == false
                                    ? " — в настройках enableMcpServer=false" : string.Empty);
                        }
                    }
                    mcpNotes.Add(note);
                }
                else if (unityDir != null)
                {
                    DevinConfigIO.WriteUnityMcpServer(unityDir, m.Command, m.Args, m.EnvKey, m.DisabledTools);
                }
            }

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
            DevinConfigIO.WritePermissions(allow, ask, deny, ManagedPermissionUniverse());

            _status = "Применено: " + selected.Count + " плагинов" +
                (pin == DevinConfigIO.PluginPin.GitSha
                    ? " (пин " + pinSha.Substring(0, Math.Min(9, pinSha.Length)) + ")"
                    : pin == DevinConfigIO.PluginPin.Local
                        ? " (local, embedded-пакет)"
                        : " (без пина)") +
                "." +
                (mcpNotes.Count > 0 ? "\n" + string.Join("\n", mcpNotes) : string.Empty) +
                (rtkNote != null ? "\n" + rtkNote : string.Empty);
        }

        /// <summary>Плагин tool-rtk включён → проверить бинарь и при необходимости
        /// предложить установку пина из catalog (одно подтверждение).</summary>
        private string EnsureRtkIfEnabled()
        {
            HarnessCatalog.PluginEntry entry = null;
            foreach (var p in _catalog.Plugins)
            {
                if (p.Id == DevinRtk.PluginId) entry = p;
            }
            bool on;
            if (entry == null || !_checked.TryGetValue(entry.PluginPath, out on) || !on)
            {
                return null;
            }
            if (!_rtkChecked) RefreshRtkStatus();
            var pinned = entry.PinnedVersion;
            if (_rtkPath != null && (string.IsNullOrEmpty(pinned) ||
                    DevinRtk.CompareVersions(_rtkVersion, pinned) == 0))
            {
                return "rtk " + _rtkVersion + " уже установлен: " + _rtkPath;
            }
            var want = pinned ?? "?";
            string ask;
            if (_rtkPath == null)
            {
                ask = "Установить rtk-oss " + want + " в " + DevinRtk.InstallDir() +
                      ", с проверкой SHA-256 ассета релиза?";
            }
            else if (!string.IsNullOrEmpty(pinned) &&
                     DevinRtk.CompareVersions(_rtkVersion, pinned) > 0)
            {
                // Установленное новее пина — это downgrade, не обновление.
                ask = "Установлен rtk " + _rtkVersion + " (" + _rtkPath + "), пин — " + want +
                      ". Переустановить на " + want +
                      ", с проверкой SHA-256 ассета релиза?";
            }
            else
            {
                ask = "Установлен rtk " + (_rtkVersion ?? "?") + " (" + _rtkPath + "), пин — " + want +
                      ". Установить rtk-oss " + want + " в " + DevinRtk.InstallDir() +
                      ", с проверкой SHA-256 ассета релиза?";
            }
            if (!EditorUtility.DisplayDialog("tool-rtk", ask, "Установить", "Пропустить"))
            {
                return "rtk не установлен — хук оставляет команды без изменений (плагин безопасен и без бинаря).";
            }
            string root, name;
            if (!TryGetPackage(out root, out name))
            {
                return "пакет harness не найден — установка rtk невозможна.";
            }
            string logPath;
            var bin = DevinRtk.Install(root, pinned, out logPath);
            RefreshRtkStatus();
            if (bin == null)
            {
                return "установка rtk не удалась — лог " + (logPath ?? "не записан") +
                    "; плагин включён, но команды не подменяются.";
            }
            return "rtk установлен: " + bin + " (лог " + logPath + ")";
        }

        /// <summary>Бинарь лежит в каталоге установки пакета, а не в PATH/homebrew?</summary>
        internal static bool RtkInInstallDir(string binPath)
        {
            if (string.IsNullOrEmpty(binPath)) return false;
            try
            {
                var dir = Path.GetDirectoryName(Path.GetFullPath(binPath));
                var inst = Path.GetFullPath(DevinRtk.InstallDir());
                return string.Equals(
                    (dir ?? string.Empty).TrimEnd(Path.DirectorySeparatorChar),
                    inst.TrimEnd(Path.DirectorySeparatorChar),
                    StringComparison.OrdinalIgnoreCase);
            }
            catch { return false; }
        }

        private void RemoveRtk()
        {
            if (_rtkPath == null) return;
            if (!RtkInInstallDir(_rtkPath))
            {
                _status = "rtk установлен вне " + DevinRtk.InstallDir() +
                    " — бинарь из PATH/homebrew не трогаем; удалите вручную: " + _rtkPath;
                return;
            }
            if (EditorUtility.DisplayDialog("Удалить rtk",
                    "Удалить бинарь " + _rtkPath + "?", "Удалить", "Отмена") &&
                DevinRtk.Remove(_rtkPath))
            {
                _status = "rtk удалён: " + _rtkPath;
            }
            RefreshRtkStatus();
        }
    }
}
