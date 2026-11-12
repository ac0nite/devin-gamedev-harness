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

        [SetUp]
        public void SetUp()
        {
            _root = Path.Combine(Path.GetTempPath(), "dh-test-" + Path.GetRandomFileName());
            Directory.CreateDirectory(Path.Combine(_root, ".devin"));
            _oldRoot = DevinConfigIO.ProjectRootOverride;
            DevinConfigIO.ProjectRootOverride = _root;
        }

        [TearDown]
        public void TearDown()
        {
            DevinConfigIO.ProjectRootOverride = _oldRoot;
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
        public void RemoveUnityMcpServer_Deletes_File_When_Only_Server()
        {
            DevinConfigIO.WriteUnityMcpServer(_root);
            Assert.True(File.Exists(DevinConfigIO.McpLocalPath));
            DevinConfigIO.RemoveUnityMcpServer();
            Assert.False(File.Exists(DevinConfigIO.McpLocalPath));
        }

        [Test]
        public void RemoveUnityMcpServer_Keeps_Foreign_Servers()
        {
            var root = JsonValue.NewObject();
            var servers = JsonValue.NewObject();
            var foreign = JsonValue.NewObject();
            foreign.Set("command", JsonValue.FromString("other"));
            servers.Set("other-server", foreign);
            root.Set("mcpServers", servers);
            DevinConfigIO.WriteFile(DevinConfigIO.McpLocalPath, root);
            DevinConfigIO.WriteUnityMcpServer(_root);

            DevinConfigIO.RemoveUnityMcpServer();

            var result = JsonParser.Parse(File.ReadAllText(DevinConfigIO.McpLocalPath));
            Assert.NotNull(result["mcpServers"]["other-server"]);
            Assert.Null(result["mcpServers"]["unity"]);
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
    }
}
