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

// 6. No forbidden patterns in shipped content
const forbidden = [/Lifetime\.Singleton/, /StartHost\s*\(/, /FindObjectOfType/, /NetworkClient\./, /NetworkServer\./];
function walk(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (/\.(cs|md|json)$/.test(e.name) && !e.name.endsWith('.asmdef')) {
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

if (errors.length) {
  console.error('validate: FAILED');
  for (const e of errors) console.error('  - ' + e);
  process.exit(1);
}
console.log(`validate: OK (${pluginDirs.length} plugins, ${catalogPaths.size} catalog paths)`);
