#!/usr/bin/env node
// Structural validation of the devin-gamedev-harness repository.
// Run: node scripts/validate.mjs   (also used in CI)
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const errors = [];
const ok = (cond, msg) => { if (!cond) errors.push(msg); };

function readJson(path) {
  return JSON.parse(readFileSync(join(root, path), 'utf8'));
}

// 1. Required top-level files
for (const f of ['package.json', '.devin-plugin/plugin.json', 'catalog.json']) {
  ok(existsSync(join(root, f)), `missing ${f}`);
}

// 2. package.json sanity
const pkg = readJson('package.json');
ok(/^com\.[a-z0-9.-]+$/.test(pkg.name || ''), 'package.json: name must be reverse-domain');
ok(pkg.unity, 'package.json: missing "unity" version field');

// 3. Meta-plugin manifest
const meta = readJson('.devin-plugin/plugin.json');
ok(/^[a-z0-9.-]+$/.test(meta.name || ''), 'plugin.json: bad name');
ok(Array.isArray(meta.requiredPlugins), 'meta plugin.json: requiredPlugins must be array');

// 4. Every plugins/* dir with .devin-plugin/plugin.json is well-formed
const pluginsDir = join(root, 'plugins');
const pluginDirs = readdirSync(pluginsDir, { withFileTypes: true })
  .filter(d => d.isDirectory()).map(d => d.name);
const catalogPluginPaths = new Set();

for (const dir of pluginDirs) {
  const manifestPath = join(pluginsDir, dir, '.devin-plugin', 'plugin.json');
  ok(existsSync(manifestPath), `plugins/${dir}: missing .devin-plugin/plugin.json`);
  if (!existsSync(manifestPath)) continue;
  const m = JSON.parse(readFileSync(manifestPath, 'utf8'));
  ok(/^[a-z0-9.-]+$/.test(m.name || ''), `plugins/${dir}: bad plugin name "${m.name}"`);
  ok(m.version, `plugins/${dir}: missing version`);
}

// 5. catalog.json consistency
const catalog = readJson('catalog.json');
ok(catalog.repoUrl, 'catalog.json: missing repoUrl');
const catalogPaths = new Set();
for (const p of [...(catalog.plugins || []), ...(catalog.libraries || []), ...(catalog.profiles || [])]) {
  const paths = p.pluginPaths || (p.pluginPath ? [p.pluginPath] : []);
  for (const pp of paths) catalogPaths.add(pp);
}
for (const pp of catalogPaths) {
  ok(pluginDirs.includes(pp.split('/').pop()), `catalog.json: unknown pluginPath "${pp}"`);
  ok(existsSync(join(root, pp)), `catalog.json: path does not exist "${pp}"`);
}

// catalog permissions: scoped rules plus raw MCP tool patterns accepted by Devin CLI
const ruleRe = /^(Exec|Read|Write|Fetch|Mcp)\(.+\)$/;
const mcpRuleRe = /^mcp__[\w*]+$/;
const checkRules = (obj, where) => {
  for (const key of ['allow', 'ask', 'deny', 'denyWhenOff']) {
    const list = obj[key];
    if (list == null) continue;
    ok(Array.isArray(list), `${where}: ${key} must be array`);
    if (!Array.isArray(list)) continue;
    for (const r of list) {
      ok(typeof r === 'string' && (ruleRe.test(r) || mcpRuleRe.test(r)), `${where}: bad rule ${JSON.stringify(r)}`);
    }
  }
};
if (catalog.permissionsBaseline) checkRules(catalog.permissionsBaseline, 'permissionsBaseline');
for (const p of catalog.permissions || []) {
  ok(p.id && p.label, `catalog.json: permissions entry missing id/label: ${JSON.stringify(p.id)}`);
  checkRules(p, `permissions[${p.id}]`);
}

// library upstream fields: "owner/repo" when present
for (const l of catalog.libraries || []) {
  if (l.upstream != null) {
    ok(/^[\w.-]+\/[\w.-]+$/.test(l.upstream), `catalog.json: bad upstream "${l.upstream}" in ${l.id}`);
  }
}

// exclusive groups: >=2 options, unique ids, default resolves, pluginPath exists
for (const g of catalog.exclusiveGroups || []) {
  const gid = g.id || '?';
  ok(g.id && g.label, `catalog.json: exclusiveGroups entry missing id/label: ${gid}`);
  const options = g.options || [];
  ok(options.length >= 2, `catalog.json: exclusiveGroups[${gid}] needs >=2 options`);
  const optIds = new Set();
  for (const o of options) {
    const oid = o.id || '?';
    ok(!optIds.has(oid), `catalog.json: exclusiveGroups[${gid}] duplicate option "${oid}"`);
    optIds.add(oid);
    if (o.pluginPath) {
      ok(existsSync(join(root, o.pluginPath)), `catalog.json: exclusiveGroups[${gid}].${oid} path does not exist "${o.pluginPath}"`);
    }
  }
  if (g.default != null) {
    ok(optIds.has(g.default), `catalog.json: exclusiveGroups[${gid}] unknown default "${g.default}"`);
  }
}

// 6. No forbidden patterns in shipped C# code. Scoped to .cs only: docs (.md/.json)
// legitimately name these APIs — references, deprecation tables, anti-pattern
// examples — and a substring scan cannot tell "mentions" from "recommends".
const forbidden = [/Lifetime\.Singleton/, /StartHost\s*\(/, /FindObjectOfType/, /NetworkClient\./, /NetworkServer\./];
function walk(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (/\.cs$/.test(e.name) && !e.name.endsWith('.asmdef')) {
      const text = readFileSync(p, 'utf8');
      for (const re of forbidden) {
        if (re.test(text)) errors.push(`${p.slice(root.length + 1)}: forbidden pattern ${re}`);
      }
    }
  }
}
walk(join(root, 'plugins'));
walk(join(root, 'Editor'));

// 7. Editor code must not reference UnityEngine.SceneManagement in runtime paths — n/a for editor tools.

// 8. .meta coverage: every non-hidden file/dir under plugins/* needs a sibling .meta
function metaWalk(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (e.name.startsWith('.') || e.name.endsWith('.meta')) continue;
    const p = join(dir, e.name);
    ok(existsSync(p + '.meta'), `missing .meta for ${p.slice(root.length + 1)}`);
    if (e.isDirectory()) metaWalk(p);
  }
}
for (const dir of pluginDirs) {
  ok(existsSync(join(pluginsDir, dir + '.meta')), `missing .meta for plugins/${dir}`);
  metaWalk(join(pluginsDir, dir));
}

// 9. Content rubric: hooks.json commands -> existing scripts; agents/skills frontmatter; orphan references
const frontmatter = (p) => {
  const m = /^---\n([\s\S]*?)\n---/.exec(readFileSync(p, 'utf8'));
  return m ? m[1] : '';
};

for (const dir of pluginDirs) {
  const pdir = join(pluginsDir, dir);
  const rel = (p) => p.slice(root.length + 1);

  const hooksFile = join(pdir, 'hooks.json');
  if (existsSync(hooksFile)) {
    try {
      const hooks = JSON.parse(readFileSync(hooksFile, 'utf8'));
      const cmds = JSON.stringify(hooks).match(/hooks\/[\w.-]+\.sh/g) || [];
      for (const c of new Set(cmds)) {
        ok(existsSync(join(pdir, c)), `${rel(hooksFile)}: missing script ${c}`);
      }
    } catch { errors.push(`${rel(hooksFile)}: invalid JSON`); }
  }

  const agentsDir = join(pdir, 'agents');
  if (existsSync(agentsDir)) {
    for (const f of readdirSync(agentsDir).filter(f => f.endsWith('.md'))) {
      const fm = frontmatter(join(agentsDir, f));
      ok(/^description:/m.test(fm), `${rel(join(agentsDir, f))}: missing description in frontmatter`);
    }
  }

  const skillsDir = join(pdir, 'skills');
  if (!existsSync(skillsDir)) continue;
  for (const s of readdirSync(skillsDir, { withFileTypes: true }).filter(d => d.isDirectory())) {
    const sdir = join(skillsDir, s.name);
    // stray dirs holding only hidden files (e.g. local .idea junk) are not skills
    if (readdirSync(sdir).every(f => f.startsWith('.'))) continue;
    const skillFile = join(sdir, 'SKILL.md');
    ok(existsSync(skillFile), `${rel(sdir)}: missing SKILL.md`);
    if (!existsSync(skillFile)) continue;
    const fm = frontmatter(skillFile);
    const body = readFileSync(skillFile, 'utf8');
    const name = (/^name:\s*(\S+)/m.exec(fm) || [])[1];
    ok(name === s.name, `${rel(skillFile)}: frontmatter name "${name}" != dir "${s.name}"`);
    ok(/^description:/m.test(fm), `${rel(skillFile)}: missing description`);
    const refsDir = join(sdir, 'references');
    if (existsSync(refsDir)) {
      for (const r of readdirSync(refsDir).filter(f => f.endsWith('.md'))) {
        ok(body.includes(r), `${rel(skillFile)}: orphan reference ${r} (not linked in SKILL.md)`);
      }
    }
  }
}

if (errors.length) {
  console.error('validate: FAILED');
  for (const e of errors) console.error('  - ' + e);
  process.exit(1);
}
console.log(`validate: OK (${pluginDirs.length} plugins, ${catalogPaths.size} catalog paths)`);
