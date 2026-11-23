using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using DevinHarness.EditorTools.Json;

namespace DevinHarness.EditorTools.Tests
{
    public sealed class JsonTests
    {
        [Test]
        public void Parse_Object_Preserves_Order_And_Foreign_Keys()
        {
            var v = JsonParser.Parse("{\"permissions\":{\"allow\":[\"a\"]},\"requiredPlugins\":[]}");
            Assert.AreEqual("permissions", v.ObjectItems[0].Key);
            Assert.AreEqual("requiredPlugins", v.ObjectItems[1].Key);
        }

        [Test]
        public void Parse_Allows_Comments_And_Trailing_Comma()
        {
            var v = JsonParser.Parse("{ // c\n \"a\": 1, \"b\": [true, null, /* x */ \"s\"], }");
            Assert.AreEqual(1, v["a"].NumberValue);
            Assert.AreEqual(3, v["b"].ArrayItems.Count);
        }

        [Test]
        public void RoundTrip_String_Escaping()
        {
            var o = JsonValue.NewObject();
            o.Set("k", JsonValue.FromString("a\"b\\c\n"));
            var back = JsonParser.Parse(o.ToString());
            Assert.AreEqual("a\"b\\c\n", back["k"].StringValue);
        }
    }

    public sealed class DevinConfigIOTests
    {
        private string _root;
        private string _oldRoot;
        private string _oldJbRoot;

        [SetUp]
        public void SetUp()
        {
            _root = Path.Combine(Path.GetTempPath(), "dh-test-" + Path.GetRandomFileName());
            Directory.CreateDirectory(Path.Combine(_root, ".devin"));
            _oldRoot = DevinConfigIO.ProjectRootOverride;
            DevinConfigIO.ProjectRootOverride = _root;
            _oldJbRoot = DevinConfigIO.JetBrainsConfigRoot;
        }

        [TearDown]
        public void TearDown()
        {
            DevinConfigIO.ProjectRootOverride = _oldRoot;
            DevinConfigIO.JetBrainsConfigRoot = _oldJbRoot;
            try { Directory.Delete(_root, true); } catch { }
        }

        [Test]
        public void WritePlugins_Preserves_Foreign_Keys()
        {
            var cfg = JsonValue.NewObject();
            var perms = JsonValue.NewObject();
            perms.Set("allow", JsonValue.NewArray());
            cfg.Set("permissions", perms);
            DevinConfigIO.WriteFile(DevinConfigIO.ConfigPath, cfg);

            DevinConfigIO.WritePlugins(new[] { "plugins/a", "plugins/b" }, "https://x.git");

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.ConfigPath));
            Assert.NotNull(result["permissions"]);
            var plugins = result["requiredPlugins"];
            Assert.AreEqual(2, plugins.ArrayItems.Count);
            Assert.AreEqual("git-subdir", plugins.ArrayItems[0]["source"].StringValue);
            Assert.AreEqual("plugins/a", plugins.ArrayItems[0]["path"].StringValue);
        }

        private const string Sha = "235f41f9ff2d9166f9648eb27a93331cc112ade3";

        private void WritePackagesLock(string source, string hash)
        {
            var deps = JsonValue.NewObject();
            var entry = JsonValue.NewObject();
            entry.Set("version", JsonValue.FromString("x"));
            entry.Set("source", JsonValue.FromString(source));
            if (hash != null) entry.Set("hash", JsonValue.FromString(hash));
            deps.Set(DevinConfigIO.HarnessPackageId, entry);
            var root = JsonValue.NewObject();
            root.Set("dependencies", deps);
            DevinConfigIO.WriteFile(
                Path.Combine(_root, "Packages", "packages-lock.json"), root);
        }

        [Test]
        public void WritePlugins_Pins_Sha_From_Packages_Lock()
        {
            WritePackagesLock("git", Sha);
            Assert.AreEqual(Sha, DevinConfigIO.ReadInstalledHarnessSha());

            DevinConfigIO.WritePlugins(new[] { "plugins/a" }, "https://x.git");

            var entry = JsonParser.Parse(File.ReadAllText(DevinConfigIO.ConfigPath))
                ["requiredPlugins"].ArrayItems[0];
            Assert.AreEqual("git-subdir", entry["source"].StringValue);
            Assert.AreEqual(Sha, entry["sha"].StringValue);
        }

        [Test]
        public void WritePlugins_Omits_Sha_For_Non_Git_Source()
        {
            WritePackagesLock("embedded", null);
            Assert.Null(DevinConfigIO.ReadInstalledHarnessSha());

            DevinConfigIO.WritePlugins(new[] { "plugins/a" }, "https://x.git");

            var entry = JsonParser.Parse(File.ReadAllText(DevinConfigIO.ConfigPath))
                ["requiredPlugins"].ArrayItems[0];
            Assert.Null(entry["sha"]);
        }

        [Test]
        public void WritePlugins_Uses_Local_Source_For_Embedded_Package()
        {
            WritePackagesLock("embedded", null);
            var pkgDir = Path.Combine(_root, "Packages", DevinConfigIO.HarnessPackageId);
            Directory.CreateDirectory(Path.Combine(pkgDir, "plugins", "a"));

            DevinConfigIO.WritePlugins(new[] { "plugins/a" }, "https://x.git");

            var entry = JsonParser.Parse(File.ReadAllText(DevinConfigIO.ConfigPath))
                ["requiredPlugins"].ArrayItems[0];
            Assert.AreEqual("local", entry["source"].StringValue);
            Assert.AreEqual(Path.Combine(pkgDir, "plugins", "a"), entry["path"].StringValue);
            Assert.Null(entry["url"]);
        }

        [Test]
        public void ReadInstalledHarnessSha_Rejects_Short_Hash()
        {
            WritePackagesLock("git", "235f41f");
            Assert.Null(DevinConfigIO.ReadInstalledHarnessSha());
        }

        [Test]
        public void ReadInstalledHarnessSha_Rejects_Non_Hex_Hash()
        {
            WritePackagesLock("git", "zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz");
            Assert.Null(DevinConfigIO.ReadInstalledHarnessSha());
        }

        [Test]
        public void WritePlugins_Keeps_Git_Subdir_When_Git_Hash_Invalid_And_Embedded_Dir_Exists()
        {
            WritePackagesLock("git", "not-a-sha");
            var pkgDir = Path.Combine(_root, "Packages", DevinConfigIO.HarnessPackageId);
            Directory.CreateDirectory(Path.Combine(pkgDir, "plugins", "a"));

            DevinConfigIO.WritePlugins(new[] { "plugins/a" }, "https://x.git");

            var entry = JsonParser.Parse(File.ReadAllText(DevinConfigIO.ConfigPath))
                ["requiredPlugins"].ArrayItems[0];
            Assert.AreEqual("git-subdir", entry["source"].StringValue);
            Assert.Null(entry["sha"]);
        }

        [Test]
        public void CleanConfig_Removes_Only_Managed_Keys()
        {
            var cfg = JsonValue.NewObject();
            cfg.Set("permissions", JsonValue.NewObject());
            cfg.Set("requiredPlugins", JsonValue.NewArray());
            cfg.Set("forbiddenPlugins", JsonValue.NewArray());
            DevinConfigIO.WriteFile(DevinConfigIO.ConfigPath, cfg);

            DevinConfigIO.CleanConfig();

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.ConfigPath));
            Assert.NotNull(result["permissions"]);
            Assert.Null(result["requiredPlugins"]);
            Assert.Null(result["forbiddenPlugins"]);
        }

        [Test]
        public void RemoveMcpServer_Deletes_File_When_Only_Server()
        {
            DevinConfigIO.WriteUnityMcpServer(_root);
            Assert.True(File.Exists(DevinConfigIO.McpLocalPath));
            DevinConfigIO.RemoveMcpServer("unity");
            Assert.False(File.Exists(DevinConfigIO.McpLocalPath));
        }

        [Test]
        public void RemoveMcpServer_Keeps_Foreign_Servers()
        {
            var root = JsonValue.NewObject();
            var servers = JsonValue.NewObject();
            var foreign = JsonValue.NewObject();
            foreign.Set("command", JsonValue.FromString("other"));
            servers.Set("other-server", foreign);
            root.Set("mcpServers", servers);
            DevinConfigIO.WriteFile(DevinConfigIO.McpLocalPath, root);
            DevinConfigIO.WriteUnityMcpServer(_root);

            DevinConfigIO.RemoveMcpServer("unity");

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            Assert.NotNull(result["mcpServers"]["other-server"]);
            Assert.Null(result["mcpServers"]["unity"]);
        }

        [Test]
        public void WriteUrlMcpServer_Writes_Url_And_Transport()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http");

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            var server = result["mcpServers"]["rider"];
            Assert.AreEqual("http://127.0.0.1:64482/stream", server["url"].StringValue);
            Assert.AreEqual("http", server["transport"].StringValue);
        }

        [Test]
        public void WriteUrlMcpServer_Preserves_User_Overridden_Url()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http");
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:63342/stream", "http");

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            var server = result["mcpServers"]["rider"];
            Assert.AreEqual("http://127.0.0.1:64482/stream", server["url"].StringValue);
        }

        [Test]
        public void WriteUrlMcpServer_Rewrites_After_Remove()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http");
            DevinConfigIO.RemoveMcpServer("rider");
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:63342/stream", "sse");

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            var server = result["mcpServers"]["rider"];
            Assert.AreEqual("http://127.0.0.1:63342/stream", server["url"].StringValue);
            Assert.AreEqual("sse", server["transport"].StringValue);
        }

        [Test]
        public void WriteMcpServers_Keep_Each_Other()
        {
            DevinConfigIO.WriteUnityMcpServer(_root);
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http");

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            Assert.NotNull(result["mcpServers"]["unity"]);
            Assert.NotNull(result["mcpServers"]["rider"]);
        }

        [Test]
        public void WriteUrlMcpServer_Force_Overrides_Url()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:1/stream", "http");
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http", force: true);

            Assert.AreEqual("http://127.0.0.1:64482/stream", DevinConfigIO.GetMcpServerUrl("rider"));
        }

        [Test]
        public void WriteUrlMcpServer_Updates_Transport_Preserving_Url()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:63342/stream", "http");
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "sse");

            var server = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["rider"];
            Assert.AreEqual("http://127.0.0.1:63342/stream", server["url"].StringValue);
            Assert.AreEqual("sse", server["transport"].StringValue);
        }

        [Test]
        public void GetMcpServerUrl_Null_When_Absent()
        {
            Assert.Null(DevinConfigIO.GetMcpServerUrl("rider"));
        }

        [Test]
        public void RiderMcpUrlCandidates_Custom_Port_Then_Default()
        {
            var jb = Path.Combine(_root, "JetBrains");
            WriteFile(Path.Combine(jb, "Rider2026.3", "options", "mcpServer.xml"),
                "<application><component name=\"McpServerSettings\">" +
                "<option name=\"enableMcpServer\" value=\"true\" />" +
                "<option name=\"mcpServerPort\" value=\"65000\" />" +
                "</component></application>");
            DevinConfigIO.JetBrainsConfigRoot = jb;

            var urls = DevinConfigIO.RiderMcpUrlCandidates();

            Assert.AreEqual("http://127.0.0.1:65000/stream", urls[0]);
            Assert.Contains("http://127.0.0.1:64482/stream", urls);
        }

        [Test]
        public void RiderMcpUrlCandidates_Newest_Version_First()
        {
            var jb = Path.Combine(_root, "JetBrains");
            WriteFile(Path.Combine(jb, "Rider2026.3", "options", "mcpServer.xml"),
                "<application><component name=\"McpServerSettings\">" +
                "<option name=\"mcpServerPort\" value=\"65003\" />" +
                "</component></application>");
            WriteFile(Path.Combine(jb, "Rider2026.10", "options", "mcpServer.xml"),
                "<application><component name=\"McpServerSettings\">" +
                "<option name=\"mcpServerPort\" value=\"65010\" />" +
                "</component></application>");
            DevinConfigIO.JetBrainsConfigRoot = jb;

            var urls = DevinConfigIO.RiderMcpUrlCandidates();

            Assert.AreEqual("http://127.0.0.1:65010/stream", urls[0]);
            Assert.AreEqual("http://127.0.0.1:65003/stream", urls[1]);
        }

        [Test]
        public void RiderMcpUrlCandidates_Skips_Invalid_Port()
        {
            var jb = Path.Combine(_root, "JetBrains");
            WriteFile(Path.Combine(jb, "Rider2026.3", "options", "mcpServer.xml"),
                "<application><component name=\"McpServerSettings\">" +
                "<option name=\"mcpServerPort\" value=\"abc/evil\" />" +
                "</component></application>");
            DevinConfigIO.JetBrainsConfigRoot = jb;

            var urls = DevinConfigIO.RiderMcpUrlCandidates();

            Assert.AreEqual(1, urls.Count);
            Assert.AreEqual("http://127.0.0.1:64482/stream", urls[0]);
        }

        [Test]
        public void RiderMcpUrlCandidates_Default_Only_Without_Settings()
        {
            DevinConfigIO.JetBrainsConfigRoot = Path.Combine(_root, "no-such-dir");

            var urls = DevinConfigIO.RiderMcpUrlCandidates();

            Assert.AreEqual(1, urls.Count);
            Assert.AreEqual("http://127.0.0.1:64482/stream", urls[0]);
        }

        [Test]
        public void RiderMcpEnabled_Reads_Flag_Or_Null()
        {
            var jb = Path.Combine(_root, "JetBrains");
            DevinConfigIO.JetBrainsConfigRoot = jb;
            Assert.Null(DevinConfigIO.RiderMcpEnabled());

            WriteFile(Path.Combine(jb, "Rider2026.3", "options", "mcpServer.xml"),
                "<application><component name=\"McpServerSettings\">" +
                "<option name=\"enableMcpServer\" value=\"false\" />" +
                "</component></application>");

            Assert.IsFalse(DevinConfigIO.RiderMcpEnabled().Value);
        }

        [Test]
        public void WriteUrlMcpServer_Preserves_Foreign_Fields()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:1/stream", "http");
            var root = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            root["mcpServers"]["rider"].Set("disabled", JsonValue.FromString("true"));
            DevinConfigIO.WriteFile(DevinConfigIO.McpLocalPath, root);

            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http", force: true);

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            var server = result["mcpServers"]["rider"];
            Assert.AreEqual("http://127.0.0.1:64482/stream", server["url"].StringValue);
            Assert.AreEqual("true", server["disabled"].StringValue);
        }

        [Test]
        public void WriteUrlMcpServer_Writes_DisabledTools()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http",
                disabledTools: new List<string> { "execute_tool", "git_status" });

            var server = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["rider"];
            var dt = server["disabledTools"];
            Assert.AreEqual(2, dt.ArrayItems.Count);
            Assert.AreEqual("execute_tool", dt.ArrayItems[0].StringValue);
            Assert.AreEqual("git_status", dt.ArrayItems[1].StringValue);
        }

        [Test]
        public void WriteUrlMcpServer_Preserved_Url_Still_Merges_DisabledTools()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http");
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:1/stream", "http",
                disabledTools: new List<string> { "execute_tool" });

            var server = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["rider"];
            Assert.AreEqual("http://127.0.0.1:64482/stream", server["url"].StringValue);
            Assert.AreEqual("execute_tool", server["disabledTools"].ArrayItems[0].StringValue);
        }

        [Test]
        public void WriteUrlMcpServer_Null_DisabledTools_Clears_Stored()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http",
                disabledTools: new List<string> { "execute_tool" });
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:1/stream", "sse");

            var server = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["rider"];
            Assert.IsNull(server["disabledTools"]);
        }

        [Test]
        public void WriteUnityMcpServer_Null_DisabledTools_Clears_Stored()
        {
            DevinConfigIO.WriteUnityMcpServer(_root,
                disabledTools: new List<string> { "editor_quit" });
            DevinConfigIO.WriteUnityMcpServer(_root);

            var server = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["unity"];
            Assert.IsNull(server["disabledTools"]);
        }

        [Test]
        public void WriteUnityMcpServer_Writes_DisabledTools()
        {
            DevinConfigIO.WriteUnityMcpServer(_root,
                disabledTools: new List<string> { "editor_quit" });

            var server = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["unity"];
            Assert.AreEqual("editor_quit", server["disabledTools"].ArrayItems[0].StringValue);
        }

        [Test]
        public void WriteUrlMcpServer_DisabledTools_Skips_Empty_And_Duplicates()
        {
            DevinConfigIO.WriteUrlMcpServer("rider", "http://127.0.0.1:64482/stream", "http",
                disabledTools: new List<string> { "execute_tool", "", null, "execute_tool", "git_status" });

            var dt = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["rider"]["disabledTools"];
            Assert.AreEqual(2, dt.ArrayItems.Count);
            Assert.AreEqual("execute_tool", dt.ArrayItems[0].StringValue);
            Assert.AreEqual("git_status", dt.ArrayItems[1].StringValue);
        }

        [Test]
        public void WriteUnityMcpServer_DisabledTools_Skips_Empty_And_Duplicates()
        {
            DevinConfigIO.WriteUnityMcpServer(_root,
                disabledTools: new List<string> { "editor_quit", "", "editor_quit" });

            var dt = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath))
                ["mcpServers"]["unity"]["disabledTools"];
            Assert.AreEqual(1, dt.ArrayItems.Count);
            Assert.AreEqual("editor_quit", dt.ArrayItems[0].StringValue);
        }

        [Test]
        public void ProbeMcpServerName_Dead_Port_Returns_Null()
        {
            Assert.Null(DevinConfigIO.ProbeMcpServerName("http://127.0.0.1:1/stream", 500));
        }

        [Test]
        public void WritePermissions_Removes_Managed_Keeps_Foreign()
        {
            var cfg = JsonValue.NewObject();
            var perms = JsonValue.NewObject();
            var allow = JsonValue.NewArray();
            allow.ArrayItems.Add(JsonValue.FromString("Exec(custom)"));
            allow.ArrayItems.Add(JsonValue.FromString("Exec(git push)"));
            perms.Set("allow", allow);
            cfg.Set("permissions", perms);
            DevinConfigIO.WriteFile(DevinConfigIO.ConfigPath, cfg);

            var managed = new HashSet<string>
            {
                "Exec(git push)", "Exec(git commit)", "Exec(git push --force)"
            };
            DevinConfigIO.WritePermissions(
                new[] { "Exec(git status)", "Exec(git commit)" },
                new string[0],
                new[] { "Exec(git push --force)" },
                managed);

            var result = DevinConfigIO.ReadConfig();
            var allowStrs = new List<string>();
            foreach (var item in result["permissions"]["allow"].ArrayItems)
            {
                allowStrs.Add(item.StringValue);
            }
            // foreign rule preserved, deselected managed rule dropped, new rules appended
            Assert.AreEqual("Exec(custom)", allowStrs[0]);
            Assert.Contains("Exec(git status)", allowStrs);
            Assert.Contains("Exec(git commit)", allowStrs);
            Assert.False(allowStrs.Contains("Exec(git push)"));

            var denyStrs = new List<string>();
            foreach (var item in result["permissions"]["deny"].ArrayItems)
            {
                denyStrs.Add(item.StringValue);
            }
            Assert.Contains("Exec(git push --force)", denyStrs);
        }

        [Test]
        public void WritePermissions_Empty_Result_Removes_Key()
        {
            var cfg = JsonValue.NewObject();
            var perms = JsonValue.NewObject();
            var allow = JsonValue.NewArray();
            allow.ArrayItems.Add(JsonValue.FromString("Exec(git push)"));
            perms.Set("allow", allow);
            cfg.Set("permissions", perms);
            cfg.Set("requiredPlugins", JsonValue.NewArray());
            DevinConfigIO.WriteFile(DevinConfigIO.ConfigPath, cfg);

            var managed = new HashSet<string> { "Exec(git push)" };
            DevinConfigIO.WritePermissions(
                new string[0], new string[0], new string[0], managed);

            var result = DevinConfigIO.ReadConfig();
            Assert.Null(result["permissions"]);
            Assert.NotNull(result["requiredPlugins"]);
        }

        [Test]
        public void AgentsBlock_Insert_And_Remove()
        {
            File.WriteAllText(Path.Combine(_root, "AGENTS.md"), "# Mine\n");
            DevinConfigIO.UpsertAgentsBlock("managed content");
            var text = File.ReadAllText(Path.Combine(_root, "AGENTS.md"));
            StringAssert.Contains(DevinConfigIO.AgentsBlockBegin, text);
            StringAssert.Contains("# Mine", text);
            StringAssert.Contains("managed content", text);

            DevinConfigIO.RemoveAgentsBlock();
            text = File.ReadAllText(Path.Combine(_root, "AGENTS.md"));
            Assert.False(text.Contains("managed content"));
            StringAssert.Contains("# Mine", text);
        }

        [Test]
        public void WriteChoice_RoundTrips_Preserves_Foreign_And_Cleans_Empty()
        {
            var cfg = JsonValue.NewObject();
            cfg.Set("user-key", JsonValue.FromString("keep"));
            DevinConfigIO.WriteFile(DevinConfigIO.ConfigPath, cfg);

            DevinConfigIO.WriteChoice("logging", "zlogger");
            var result = DevinConfigIO.ReadConfig();
            Assert.AreEqual("zlogger", DevinConfigIO.GetChoice(result, "logging"));
            Assert.AreEqual("keep", result["user-key"].StringValue);

            DevinConfigIO.WriteChoice("logging", null);
            result = DevinConfigIO.ReadConfig();
            Assert.Null(DevinConfigIO.GetChoice(result, "logging"));
            Assert.Null(result["harness"]);
            Assert.AreEqual("keep", result["user-key"].StringValue);
        }

        [Test]
        public void CleanManagedPermissions_Removes_Managed_Keeps_Foreign()
        {
            var cfg = JsonValue.NewObject();
            var perms = JsonValue.NewObject();
            var allow = JsonValue.NewArray();
            allow.ArrayItems.Add(JsonValue.FromString("Exec(git status)"));
            allow.ArrayItems.Add(JsonValue.FromString("Exec(custom)"));
            perms.Set("allow", allow);
            cfg.Set("permissions", perms);
            DevinConfigIO.WriteFile(DevinConfigIO.ConfigPath, cfg);

            var managed = new HashSet<string> { "Exec(git status)" };
            DevinConfigIO.CleanManagedPermissions(managed);

            var result = DevinConfigIO.ReadConfig();
            Assert.AreEqual(1, result["permissions"]["allow"].ArrayItems.Count);
            Assert.AreEqual("Exec(custom)", result["permissions"]["allow"].ArrayItems[0].StringValue);
        }

        [Test]
        public void CleanManagedPermissions_No_Managed_Rules_Leaves_File()
        {
            var cfg = JsonValue.NewObject();
            var perms = JsonValue.NewObject();
            var allow = JsonValue.NewArray();
            allow.ArrayItems.Add(JsonValue.FromString("Exec(custom)"));
            perms.Set("allow", allow);
            cfg.Set("permissions", perms);
            DevinConfigIO.WriteFile(DevinConfigIO.ConfigPath, cfg);
            var before = File.ReadAllText(DevinConfigIO.ConfigPath);

            var managed = new HashSet<string> { "Exec(git status)" };
            DevinConfigIO.CleanManagedPermissions(managed);

            Assert.AreEqual(before, File.ReadAllText(DevinConfigIO.ConfigPath));
        }

        [Test]
        public void CleanManagedPermissions_Without_Config_Creates_Nothing()
        {
            var managed = new HashSet<string> { "Exec(git status)" };
            DevinConfigIO.CleanManagedPermissions(managed);
            Assert.False(File.Exists(DevinConfigIO.ConfigPath));
        }

        [Test]
        public void FindMaterializedArtifacts_Matches_Identical_Entries_Only()
        {
            var pluginDir = Path.Combine(_root, "plugin-src", "proc");
            WriteFile(Path.Combine(pluginDir, "skills", "s1", "SKILL.md"), "skill-one");
            WriteFile(Path.Combine(pluginDir, "agents", "rev.md"), "agent-one");
            WriteFile(Path.Combine(pluginDir, "AGENTS.md"), "rules-one");
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, "skills", "s1", "SKILL.md"), "skill-one");
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, "skills", "user-skill", "SKILL.md"), "mine");
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, "agents", "rev.md"), "agent-one");
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, "rules", "proc.md"), "rules-one");
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, "rules", "edited.md"), "rules-one-plus");

            var found = DevinConfigIO.FindMaterializedArtifacts(new List<string> { pluginDir });

            Assert.AreEqual(3, found.Count);
            Assert.True(found.Contains(Path.Combine(DevinConfigIO.DevinDir, "skills", "s1")));
            Assert.True(found.Contains(Path.Combine(DevinConfigIO.DevinDir, "agents", "rev.md")));
            Assert.True(found.Contains(Path.Combine(DevinConfigIO.DevinDir, "rules", "proc.md")));
        }

        [Test]
        public void RemoveMaterializedArtifacts_Deletes_Found_Only()
        {
            var pluginDir = Path.Combine(_root, "plugin-src", "proc");
            WriteFile(Path.Combine(pluginDir, "skills", "s1", "SKILL.md"), "skill-one");
            var skill = Path.Combine(DevinConfigIO.DevinDir, "skills", "s1");
            var userSkill = Path.Combine(DevinConfigIO.DevinDir, "skills", "user-skill");
            WriteFile(Path.Combine(skill, "SKILL.md"), "skill-one");
            WriteFile(Path.Combine(userSkill, "SKILL.md"), "mine");

            var found = DevinConfigIO.FindMaterializedArtifacts(new List<string> { pluginDir });
            DevinConfigIO.RemoveMaterializedArtifacts(found);

            Assert.False(Directory.Exists(skill));
            Assert.True(File.Exists(Path.Combine(userSkill, "SKILL.md")));
        }

        [Test]
        public void CleanPluginHooks_Removes_Plugin_Commands_Keeps_Foreign()
        {
            var pluginDir = Path.Combine(_root, "plugin-src", "proc");
            var hooks = JsonValue.NewObject();
            var groups = JsonValue.NewArray();
            var g1 = JsonValue.NewObject();
            var h1 = JsonValue.NewArray();
            var plugin = JsonValue.NewObject();
            plugin.Set("command", JsonValue.FromString("bash \"" + pluginDir + "/hooks/run.sh\""));
            var foreign = JsonValue.NewObject();
            foreign.Set("command", JsonValue.FromString("bash ./local.sh"));
            h1.ArrayItems.Add(plugin);
            h1.ArrayItems.Add(foreign);
            g1.Set("hooks", h1);
            groups.ArrayItems.Add(g1);
            hooks.Set("SessionStart", groups);
            DevinConfigIO.WriteFile(DevinConfigIO.HooksPath, hooks);

            Assert.True(DevinConfigIO.HooksReferencePluginDirs(new List<string> { pluginDir }));
            Assert.True(DevinConfigIO.CleanPluginHooks(new List<string> { pluginDir }));

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.HooksPath));
            var remaining = result["SessionStart"].ArrayItems[0]["hooks"].ArrayItems;
            Assert.AreEqual(1, remaining.Count);
            Assert.AreEqual("bash ./local.sh", remaining[0]["command"].StringValue);
        }

        [Test]
        public void CleanPluginHooks_Deletes_File_When_Empty()
        {
            var pluginDir = Path.Combine(_root, "plugin-src", "proc");
            var hooks = JsonValue.NewObject();
            var groups = JsonValue.NewArray();
            var g1 = JsonValue.NewObject();
            var h1 = JsonValue.NewArray();
            var plugin = JsonValue.NewObject();
            plugin.Set("command", JsonValue.FromString("bash \"" + pluginDir + "/hooks/run.sh\""));
            h1.ArrayItems.Add(plugin);
            g1.Set("hooks", h1);
            groups.ArrayItems.Add(g1);
            hooks.Set("SessionStart", groups);
            DevinConfigIO.WriteFile(DevinConfigIO.HooksPath, hooks);

            Assert.True(DevinConfigIO.CleanPluginHooks(new List<string> { pluginDir }));
            Assert.False(File.Exists(DevinConfigIO.HooksPath));
        }

        [Test]
        public void PruneDevinDir_Removes_DSStore_And_Empty_Dirs()
        {
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, ".DS_Store"), "x");
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, "skills", ".DS_Store"), "x");
            Directory.CreateDirectory(Path.Combine(DevinConfigIO.DevinDir, "agents"));

            DevinConfigIO.PruneDevinDir();

            Assert.False(Directory.Exists(DevinConfigIO.DevinDir));
        }

        [Test]
        public void PruneDevinDir_Keeps_Real_Content()
        {
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, ".DS_Store"), "x");
            WriteFile(Path.Combine(DevinConfigIO.DevinDir, "keep.txt"), "mine");

            DevinConfigIO.PruneDevinDir();

            Assert.True(File.Exists(Path.Combine(DevinConfigIO.DevinDir, "keep.txt")));
        }

        private static void WriteFile(string path, string content)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            File.WriteAllText(path, content);
        }
    }

    public sealed class DevinRtkTests
    {
        [Test]
        public void ParseVersion_Handles_Tag_And_Banner()
        {
            Assert.AreEqual("1.2.0", DevinRtk.ParseVersion("v1.2.0"));
            Assert.AreEqual("1.2.0", DevinRtk.ParseVersion("rtk 1.2.0"));
            Assert.AreEqual("1.2.0", DevinRtk.ParseVersion("  rtk 1.2.0\n"));
            Assert.AreEqual("1.2", DevinRtk.ParseVersion("1.2"));
            Assert.IsNull(DevinRtk.ParseVersion(""));
            Assert.IsNull(DevinRtk.ParseVersion("no version"));
        }

        [Test]
        public void CompareVersions_Orders_Semver()
        {
            Assert.AreEqual(0, DevinRtk.CompareVersions("1.2.0", "v1.2.0"));
            Assert.Less(DevinRtk.CompareVersions("1.1.9", "1.2.0"), 0);
            Assert.Greater(DevinRtk.CompareVersions("1.2.1", "1.2.0"), 0);
            Assert.Less(DevinRtk.CompareVersions(null, "1.2.0"), 0);
        }
    }
}
