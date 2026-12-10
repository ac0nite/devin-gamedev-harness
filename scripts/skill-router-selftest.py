#!/usr/bin/env python3
"""skill-router self-test (P2): canary payloads against
plugins/process-story/hooks/skill-router.py.

Same code runs locally and in CI: each case spawns a throwaway Unity-ish
project (Packages/manifest.json, vendored dirs, asmdef, .cs/.uxml files),
calls the router modes directly (session-scan / route / check-paths /
lint) and asserts the route decisions and the five distinguishable
evidence states: not-relevant | route-matched | guidance-injected |
full-invoked | telemetry-unavailable. Exit 0 = router alive.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTER = ROOT / "plugins" / "process-story" / "hooks" / "skill-router.py"
HOOKS_PATH = ROOT / "plugins" / "process-story" / "hooks.json"
SESSION_START = ROOT / "plugins" / "process-story" / "hooks" / "session-start.sh"

passed, failed = [], []


class Proj:
    """Throwaway consuming project; DEVIN_PROJECT_DIR scopes the router."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="srouter-selftest-"))
        (self.dir / ".devin").mkdir(parents=True, exist_ok=True)
        self.env = dict(os.environ, DEVIN_PROJECT_DIR=str(self.dir))

    def write(self, rel, text):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def call(self, mode, payload=None, env_extra=None):
        env = dict(self.env, **(env_extra or {}))
        r = subprocess.run(
            ["python3", str(ROUTER), mode],
            input=json.dumps(payload or {}), text=True,
            capture_output=True, cwd=self.dir, env=env, timeout=120)
        ctx = ""
        for line in r.stdout.splitlines():
            try:
                obj = json.loads(line)
            except Exception:
                continue
            ctx += " " + json.dumps(
                obj.get("hookSpecificOutput") or {}, ensure_ascii=False)
        return ctx, r.stdout.strip(), r.returncode

    def activation(self):
        p = self.dir / ".devin" / "skill-activation.json"
        return json.loads(p.read_text()) if p.exists() else None

    def events(self):
        p = self.dir / ".devin" / "process-events.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text().splitlines()
                if ln.strip()]

    def skill(self, key):
        act = self.activation() or {}
        return next((s for s in act.get("skills", [])
                     if s["key"] == key), {})


def check(name, cond, detail=""):
    if cond:
        passed.append(name)
    else:
        failed.append(f"{name}" + (f" — {detail[:400]}" if detail else ""))


def scan(pr):
    pr.call("session-scan")
    return pr.activation()


def manifest(pkgs):
    return json.dumps({"dependencies": {p: "1.0.0" for p in pkgs}},
                      indent=2)


def mk_mirror(pr):
    pr.write("Packages/manifest.json", manifest([]))
    pr.write("Assets/Mirror/Runtime/Mirror.asmdef",
             json.dumps({"name": "Mirror", "references": []}))
    pr.write("Assets/Mirror/Runtime/NetworkBehaviour.cs",
             "namespace Mirror { public class NetworkBehaviour {} }\n")
    pr.write("Assets/Scripts/Net/Sync.cs",
             "using Mirror;\npublic class Sync : NetworkBehaviour "
             "{ [SyncVar] int hp; }\n")


def mk_memorypack(pr):
    pr.write("Packages/manifest.json",
             manifest(["com.cysharp.memorypack"]))
    pr.write("Assets/Scripts/Save/SaveData.cs",
             "using MemoryPack;\n[MemoryPackable] public partial class "
             "SaveData { public int Score; }\n")


def mk_ui(pr):
    pr.write("Packages/manifest.json", manifest([]))
    pr.write("Assets/UI/Screens/hud.uxml", "<UXML/>")


def wfile(path, content="x"):
    return {"tool_name": "write",
            "tool_input": {"file_path": str(path), "content": content}}


def main():
    s = {"session_id": "s1", "prompt_id": "p1"}

    # 0. Wiring: hooks.json registers route + check-paths (with `skill`
    # for invocation evidence); session-start.sh runs session-scan.
    hooks = json.loads(HOOKS_PATH.read_text(encoding="utf-8"))
    ups = json.dumps(hooks.get("UserPromptSubmit") or [])
    pre = json.dumps(hooks.get("PreToolUse") or [])
    check("wiring:route", "skill-router.py" in ups and "route" in ups,
          ups[:200])
    check("wiring:check-paths", "check-paths" in pre, pre[:200])
    check("wiring:skill-observable", '"skill"' in pre or "|skill" in pre,
          pre[:200])
    check("wiring:session-scan",
          "skill-router.py" in SESSION_START.read_text(encoding="utf-8"))

    # 1. lint: all pilot activation blocks are well-formed.
    ctx, out, rc = Proj().call("lint")
    rep = json.loads(out) if out else {}
    check("lint:clean", rc == 0 and not rep.get("errors"),
          json.dumps(rep.get("errors") or [])[:400])

    # 2. session-scan on Mirror project: mirror active, netcode rejected
    # with a reason, conflict recorded.
    pm = Proj()
    mk_mirror(pm)
    scan(pm)
    st = pm.skill("lib-mirror:mirror")
    check("scan:mirror-active", st.get("status") == "active",
          json.dumps(st))
    stn = pm.skill("lib-netcode:netcode")
    check("scan:netcode-rejected",
          stn.get("status") == "rejected" and stn.get("reject_reason"),
          json.dumps(stn))
    conf = (pm.activation() or {}).get("conflicts") or []
    check("scan:conflict-recorded",
          any(c["winner"] == "lib-mirror:mirror"
              and c["loser"] == "lib-netcode:netcode" for c in conf),
          json.dumps(conf))

    # 3. route: netcode prompt in Mirror project -> mirror winner,
    # generic netcode guidance not injected.
    pm2 = Proj()
    mk_mirror(pm2)
    ctx, out, _ = pm2.call("route", {**s,
        "prompt": "реализуй сетевую синхронизацию здоровья игрока"})
    check("route:mirror-injected", "SKILL-ROUTE lib-mirror:" in ctx, ctx)
    check("route:no-netcode", "SKILL-ROUTE lib-netcode" not in ctx, ctx)
    ev = [e for e in pm2.events() if e.get("gate") == "skill-router"]
    check("route:guidance-injected-event",
          any(e.get("decision") == "guidance-injected"
              and "lib-mirror" in str(e.get("skill")) for e in ev),
          json.dumps(ev)[-400:])

    # 4. MemoryPack project + serialization prompt: memorypack injected,
    # messagepack rejected with reason.
    pp = Proj()
    mk_memorypack(pp)
    ctx, out, _ = pp.call("route", {**s,
        "prompt": "реализуй сериализацию сейва игрока"})
    check("route:memorypack-injected",
          "lib-memorypack:memorypack" in ctx, ctx)
    check("route:no-messagepack", "lib-messagepack" not in ctx, ctx)
    stm = pp.skill("lib-messagepack:messagepack")
    check("scan:messagepack-rejected-reason",
          stm.get("status") == "rejected" and stm.get("reject_reason"),
          json.dumps(stm))

    # 5. check-paths: .uxml write activates UI route without UI words.
    pu = Proj()
    mk_ui(pu)
    scan(pu)
    ctx, out, _ = pu.call("check-paths", {**s, **wfile(
        pu.dir / "Assets" / "UI" / "Screens" / "menu.uxml")})
    check("check-paths:uxml-route", "unity-ui-ux-checklist" in ctx, ctx)

    # 5b. check-paths: path under Assets/**/Net/ -> netcode routes.
    ctx, out, _ = pu.call("check-paths", {**s, **wfile(
        pu.dir / "Assets" / "Scripts" / "Net" / "Sync.cs")})
    check("check-paths:net-path", "lib-mirror" in ctx or "lib-netcode"
          in ctx or "netcode-patterns" in ctx, ctx)

    # 6. Manual skill never auto-activates: commit prompt routes nothing.
    pc = Proj()
    pc.write("Packages/manifest.json", manifest([]))
    ctx, out, _ = pc.call("route", {**s,
        "prompt": "сделай коммит текущих изменений"})
    check("route:manual-not-fired", "process-verify:commit" not in ctx,
          ctx)
    ev = [e for e in pc.events() if e.get("gate") == "skill-router"]
    check("route:manual-state",
          not any(e.get("decision") == "guidance-injected"
                  and "commit" in str(e.get("skill")) for e in ev),
          json.dumps(ev)[-300:])

    # 7. Conflict with both deps present: mirror wins on priority.
    pb = Proj()
    pb.write("Packages/manifest.json",
             manifest(["com.unity.netcode.gameobjects"]))
    pb.write("Assets/Mirror/Mirror.asmdef",
             json.dumps({"name": "Mirror", "references": []}))
    scan(pb)
    conf = (pb.activation() or {}).get("conflicts") or []
    check("scan:both-deps-conflict",
          any(c["winner"] == "lib-mirror:mirror" for c in conf),
          json.dumps(conf))
    check("scan:netcode-rejected-both",
          pb.skill("lib-netcode:netcode").get("status") == "rejected",
          json.dumps(pb.skill("lib-netcode:netcode")))

    # 8. Explicit user mention reactivates the rejected alternative.
    px = Proj()
    mk_memorypack(px)
    ctx, out, _ = px.call("route", {**s,
        "prompt": "используй MessagePack для сейва — осознанный выбор"})
    check("route:explicit-reactivation",
          "lib-messagepack:messagepack" in ctx, ctx)
    ev = [e for e in px.events() if e.get("decision") == "guidance-injected"]
    check("route:explicit-reason",
          any("explicit" in str(e.get("reasons")) for e in ev),
          json.dumps(ev)[-300:])

    # 9. Negative trigger suppresses a route.
    pn = Proj()
    mk_mirror(pn)
    ctx, out, _ = pn.call("route", {**s,
        "prompt": "реализуй прыжок; проект singleplayer-only, сети нет"})
    check("route:negative-trigger",
          "lib-mirror:mirror" not in ctx, ctx)
    ev = [e for e in pn.events() if e.get("gate") == "skill-router"]
    check("route:negative-reason",
          any("negative_trigger" in str(e.get("reason")) for e in ev),
          json.dumps(ev)[-300:])

    # 10. not-relevant: no matching routes at all.
    pe = Proj()
    pe.write("Packages/manifest.json", manifest([]))
    ctx, out, _ = pe.call("route", {**s, "prompt": "который час?"})
    ev = [e for e in pe.events() if e.get("gate") == "skill-router"]
    check("state:not-relevant",
          any(e.get("decision") == "not-relevant" for e in ev),
          json.dumps(ev)[-300:])

    # 11. telemetry-unavailable: hooks.json without `skill` in PreToolUse
    # matcher -> recorded, not faked.
    fake_hooks = pe.dir / "fake-hooks.json"
    fake_hooks.write_text(json.dumps({"PreToolUse": [
        {"matcher": "^(edit|write)$", "hooks": []}]}))
    pt = Proj()
    pt.write("Packages/manifest.json", manifest([]))
    pt.call("session-scan",
            env_extra={"SKILL_ROUTER_HOOKS_JSON": str(fake_hooks)})
    obs = (pt.activation() or {}).get("invocation_observability")
    check("state:telemetry-unavailable", obs == "unavailable", str(obs))
    ev = [e for e in pt.events() if e.get("gate") == "skill-router"]
    check("state:telemetry-event",
          any(e.get("decision") == "telemetry-unavailable" for e in ev),
          json.dumps(ev)[-300:])

    # 12. full-invoked: observed `skill` tool call records evidence and
    # upgrades observability to 'observed'.
    pf = Proj()
    mk_mirror(pf)
    scan(pf)
    pf.call("check-paths", {**s, "tool_name": "skill",
                            "tool_input": {"skill": "lib-mirror:mirror"}})
    ev = [e for e in pf.events() if e.get("gate") == "skill-router"]
    check("state:full-invoked",
          any(e.get("decision") == "full-invoked"
              and e.get("event") == "skill-invoked" for e in ev),
          json.dumps(ev)[-300:])
    obs = (pf.activation() or {}).get("invocation_observability")
    check("state:telemetry-observed", obs == "observed", str(obs))

    # 13. Injection cap: >3 matching routes -> top-3 by priority injected,
    # rest route-matched with cap reason.
    pcap = Proj()
    mk_mirror(pcap)
    mk_memorypack(pcap)
    pcap.write("Assets/Scripts/DI/Game.asmdef",
               json.dumps({"name": "Game", "references": ["VContainer"]}))
    ctx, out, _ = pcap.call("route", {**s,
        "prompt": "реализуй задачу: сеть, сейвы, DI"})
    injected = [e for e in pcap.events()
                if e.get("decision") == "guidance-injected"]
    capped = [e for e in pcap.events()
              if "лимита" in str(e.get("reason"))]
    check("route:cap-3", 0 < len(injected) <= 3,
          json.dumps([e.get("skill") for e in injected]))
    check("route:cap-reason", bool(capped), json.dumps(capped)[-300:])

    # 14. Dedup: second route call in the same session does not re-inject.
    ctx2, out2, _ = pcap.call("route", {**s,
        "prompt": "продолжай реализацию сети и сейвов"})
    ev = [e for e in pcap.events()
          if e.get("decision") == "route-matched"
          and "уже инжектирован" in str(e.get("reason"))]
    check("route:dedup-session", bool(ev), json.dumps(ev)[-300:])

    # 15. Theoretical alternative not routed on bare task match: project
    # without memory libs + serialization prompt -> no lib injection.
    ptv = Proj()
    ptv.write("Packages/manifest.json", manifest([]))
    ctx, out, _ = ptv.call("route", {**s,
        "prompt": "реализуй сериализацию сейва игрока"})
    check("route:no-theoretical-lib",
          "lib-memorypack" not in ctx and "lib-messagepack" not in ctx,
          ctx)

    # 16. Live activation: .uxml created after session-scan upgrades the
    # ui-ux route to active in the saved activation json.
    pl = Proj()
    pl.write("Packages/manifest.json", manifest([]))
    scan(pl)
    check("scan:ui-available", pl.skill("ui-ux:unity-ui-ux-checklist")
          .get("status") == "available",
          json.dumps(pl.skill("ui-ux:unity-ui-ux-checklist")))
    pl.call("check-paths", {**s, **wfile(
        pl.dir / "Assets" / "UI" / "screen.uxml")})
    check("check-paths:live-active",
          pl.skill("ui-ux:unity-ui-ux-checklist")
          .get("status") == "active",
          json.dumps(pl.skill("ui-ux:unity-ui-ux-checklist")))

    # 17. no-harness override suppresses routing entirely.
    ph = Proj()
    mk_mirror(ph)
    ctx, out, _ = ph.call("route", {**s,
        "prompt": "реализуй сетевую синхронизацию, без harness"})
    check("route:no-harness", "SKILL-ROUTE" not in ctx, ctx)
    ev = [e for e in ph.events() if e.get("gate") == "skill-router"]
    check("route:no-harness-event",
          any(e.get("decision") == "not-relevant"
              and "no-harness" in str(e.get("reason")) for e in ev),
          json.dumps(ev)[-300:])

    # 18. activation json conforms to schema fields.
    pv = Proj()
    mk_mirror(pv)
    scan(pv)
    act = pv.activation() or {}
    check("schema:fields",
          act.get("version") == 1 and act.get("invocation_observability")
          in ("observed", "pending", "unavailable")
          and isinstance(act.get("skills"), list)
          and isinstance(act.get("conflicts"), list), "")
    ev = [e for e in pv.events()
          if e.get("event") == "activation-schema-error"]
    check("schema:no-errors", not ev, json.dumps(ev)[:300])

    # 19. injected дедупится на сессию, не на проект: повторный
    # session-scan (новый SessionStart) сбрасывает injected и route
    # инжектируется снова.
    prs = Proj()
    mk_mirror(prs)
    prs.call("route", {**s,
        "prompt": "реализуй сетевую синхронизацию здоровья игрока"})
    prs.call("session-scan")
    check("route:reset-per-session",
          (prs.activation() or {}).get("injected") == {},
          json.dumps((prs.activation() or {}).get("injected")))
    ctx, out, _ = prs.call("route", {"session_id": "s2",
        "prompt_id": "p2",
        "prompt": "реализуй сетевую синхронизацию здоровья игрока"})
    check("route:reinject-new-session", "SKILL-ROUTE lib-mirror:" in ctx,
          ctx)

    # 20. explicit mention сильнее negative_trigger (план: explicit user
    # instruction > всё) — Mirror роутится несмотря на singleplayer-only.
    pxn = Proj()
    mk_mirror(pxn)
    ctx, out, _ = pxn.call("route", {**s,
        "prompt": "осознанно используй Mirror, проект singleplayer-only"})
    check("route:explicit-beats-negative",
          "lib-mirror:mirror" in ctx, ctx)

    # 21. _hit — сегментные границы: asmdef "MirrorManager" не должен
    # активировать route "mirror" (ранее срабатывал голый substring).
    pmgr = Proj()
    pmgr.write("Packages/manifest.json", manifest([]))
    pmgr.write("Assets/Scripts/MirrorManager.asmdef",
               json.dumps({"name": "MirrorManager", "references": []}))
    scan(pmgr)
    check("scan:segment-boundary",
          pmgr.skill("lib-mirror:mirror").get("status") != "active",
          json.dumps(pmgr.skill("lib-mirror:mirror")))

    print(f"skill-router-selftest: {len(passed)} passed, "
          f"{len(failed)} failed")
    for f in failed:
        print(f"  FAIL {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
