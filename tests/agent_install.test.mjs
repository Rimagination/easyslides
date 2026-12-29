import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';
import { install } from '../dsh/install.mjs';

function fixture(t) {
  const home = mkdtempSync(join(tmpdir(), 'EasySlides 用户 '));
  t.after(() => rmSync(home, { recursive: true, force: true }));
  const source = join(home, 'npm', 'runtime');
  const write = (name, data) => {
    const file = join(source, name);
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data));
  };
  const policy = JSON.parse(readFileSync(new URL('../templates/template_policy.json', import.meta.url)));
  write('templates/template_policy.json', policy);
  write('bundle_manifest.json', { schema_version: 'easyslides.plugin_bundle.v1', status: 'pass',
    plugin: 'easyslides', layouts: policy.official_template_ids });
  write('.codex-plugin/plugin.json', { name: 'easyslides', version: '1.0.0' });
  for (const id of policy.official_template_ids) write('templates/layouts/' + id + '/layouts.json', {});
  for (const file of ['SKILL.md', 'scripts/easyslides.py', 'requirements.txt', 'workflows/routing.md',
    'references/default-academic-template.md', 'skills/easyslides-clarify/SKILL.md',
    'skills/easyslides-distill/SKILL.md']) write(file, 'fixture');
  write('skills/easyslides/SKILL.md', '---\nname: easyslides\ndescription: Test\n---\n# Real guide');
  return { home, source, execute: () => assert.fail('unexpected subprocess') };
}

test('npx registers a durable skill, independent of its temporary npm cache', t => {
  const opts = fixture(t);
  const first = install(['install', 'qoder'], opts);
  assert.equal(first.entry, join(opts.home, '.qoder', 'skills', 'easyslides', 'SKILL.md'));
  assert.match(readFileSync(first.entry, 'utf8'), /references\/qoder.md/);
  rmSync(opts.source, { recursive: true });
  assert.equal(install(['install', 'qoder'], opts).status, 'already_installed');
  const custom = install(['install', '--skills-dir', join(opts.home, 'custom')], opts);
  assert.equal(custom.entry, join(opts.home, 'custom', 'easyslides', 'SKILL.md'));
  assert.equal(custom.version, '1.0.0');
});

test('standalone installer downloads only the npm package once and skips lifecycle hooks', t => {
  const { home, source } = fixture(t);
  let downloads = 0;
  function execute(command, args, cwd, timeout) {
    assert.equal(command, 'npm');
    assert.ok(args.includes('--ignore-scripts') && args.includes('easyslides@latest'));
    assert.ok(timeout > 0 && timeout < 180000);
    downloads++;
    mkdirSync(join(cwd, 'node_modules/easyslides'), { recursive: true });
    renameSync(source, join(cwd, 'node_modules/easyslides/runtime'));
  }
  for (const host of ['claude', 'agents', 'claude']) install(['install', host], { home, execute });
  assert.equal(downloads, 1);
});

function setRelease(source, version) {
  writeFileSync(join(source, '.codex-plugin/plugin.json'), JSON.stringify({ name: 'easyslides', version }));
}

test('Codex verifies native registration, rolls back errors and updates a stale cache', t => {
  const opts = fixture(t);
  const row = { installed: true, enabled: true, version: '1.0.0', name: 'easyslides',
    pluginId: 'easyslides@easyslides-npm' };
  let added = 0;
  opts.execute = (command, args, cwd) => {
    assert.equal(command, 'codex');
    switch (args[1]) {
      case '--help': return 'marketplace add';
      case 'list': return JSON.stringify({ installed: added ? [row] : [] });
      case 'marketplace': {
        const manifest = JSON.parse(readFileSync(join(cwd, '.agents/plugins/marketplace.json')));
        assert.equal(manifest.plugins[0].source.path, './runtime');
        return JSON.stringify({ installedRoot: cwd, marketplaceName: manifest.name });
      }
      case 'add':
        assert.equal(args[2], row.pluginId);
        added++;
        row.source = { source: 'local', path: join(cwd, 'runtime') };
        row.version = JSON.parse(readFileSync(join(cwd, 'runtime/.codex-plugin/plugin.json'))).version;
        if (row.version === '2.0.0') throw Error('activation failed');
        return JSON.stringify({ ...row, installedPath: join(cwd, 'runtime') });
      default: assert.fail(args.join(' '));
    }
  };
  assert.equal(install(['install', 'codex'], opts).mode, 'codex-plugin');
  assert.equal(install(['install', 'codex'], opts).status, 'already_installed');
  assert.equal(added, 1);
  row.enabled = false;
  assert.throws(() => install(['install', 'codex'], opts), /disabled/);
  assert.throws(() => install(['update', 'codex'], opts), /disabled/);
  assert.equal(existsSync(join(opts.home, '.agents/skills/easyslides')), false);
  row.enabled = true;
  setRelease(opts.source, '2.0.0');
  assert.throws(() => install(['update', 'codex'], opts), /activation failed/);
  assert.equal(added, 3);
  assert.equal(row.version, '1.0.0');
  assert.equal(install(['install', 'agents'], opts).version, '1.0.0');
  // Updating the shared Skill first leaves the native plugin cache on its old release.
  setRelease(opts.source, '2.1.0');
  install(['update', 'agents'], opts);
  const result = install(['update', 'codex'], opts);
  assert.equal(result.previousVersion, '1.0.0');
  assert.equal(row.version, '2.1.0');
  assert.equal(install(['update', 'codex'], opts).status, 'up_to_date');
  assert.equal(added, 4);
});

test('Codex falls back for missing CLI only, never after a registration error', t => {
  const opts = fixture(t);
  opts.execute = () => { throw Error('access denied'); };
  assert.throws(() => install(['install', 'codex'], opts), /access denied/);
  opts.execute = () => { throw Object.assign(Error('not found'), { code: 'ENOENT' }); };
  assert.equal(install(['install', 'codex'], opts).mode, 'skill');
});

test('preserves existing files and rejects partial runtime before registration', t => {
  const opts = fixture(t);
  const skill = join(opts.home, '.agents/skills/easyslides');
  mkdirSync(skill, { recursive: true });
  writeFileSync(join(skill, 'SKILL.md'), 'user content');
  assert.throws(() => install(['install', 'agents'], opts), /preserved/);
  assert.equal(readFileSync(join(skill, 'SKILL.md'), 'utf8'), 'user content');
  rmSync(join(opts.source, 'scripts/easyslides.py'));
  assert.throws(() => install(['install', 'qoder'], opts), /Incomplete/);
  assert.equal(existsSync(join(opts.home, '.easyslides/agent')), false);
  assert.equal(existsSync(join(opts.home, '.qoder/skills/easyslides')), false);
});

test('a failed npm download leaves no successful installation or skill', t => {
  const { home } = fixture(t);
  const execute = () => { throw Error('timed out'); };
  assert.throws(() => install(['install', 'agents'], { home, execute }), /timed out/);
  assert.equal(existsSync(join(home, '.easyslides/agent')), false);
  assert.equal(existsSync(join(home, '.agents/skills/easyslides')), false);
});

test('update pins latest, backs up the old runtime and skips further downloads', t => {
  const opts = fixture(t);
  const { home, source } = opts;
  const first = install(['install', 'qoder'], opts);
  install(['install', 'claude'], opts);
  const base = join(home, '.easyslides/agent');
  writeFileSync(join(base, 'settings'), 'keep');
  const before = readFileSync(first.entry, 'utf8');
  setRelease(source, '1.1.0');
  writeFileSync(join(source, 'skills/easyslides/SKILL.md'), '---\nname: easyslides\ndescription: New\n---\n');
  let downloads = 0;
  function execute(command, args, cwd) {
    assert.equal(command, 'npm');
    if (args[0] === 'view') {
      assert.equal(args[1], 'easyslides@latest');
      return '"1.1.0"';
    }
    assert.deepEqual(args.slice(0, 2), ['install', 'easyslides@1.1.0']);
    assert.ok(args.includes('--ignore-scripts'));
    downloads++;
    mkdirSync(join(cwd, 'node_modules/easyslides'), { recursive: true });
    renameSync(source, join(cwd, 'node_modules/easyslides/runtime'));
  }
  const result = install(['update', 'qoder'], { home, execute });
  assert.equal(result.status, 'updated');
  assert.equal(result.previousVersion, '1.0.0');
  assert.equal(result.version, '1.1.0');
  assert.equal(readFileSync(join(result.backup, 'SKILL.md'), 'utf8'), before);
  assert.equal(JSON.parse(readFileSync(join(result.backup, 'runtime/.codex-plugin/plugin.json'))).version, '1.0.0');
  assert.equal(readFileSync(join(base, 'settings'), 'utf8'), 'keep');
  assert.match(readFileSync(first.entry, 'utf8'), /description: New/);
  for (const host of ['qoder', 'claude']) {
    assert.equal(install(['update', host], { home, execute }).status, 'up_to_date');
  }
  assert.equal(downloads, 1);
});

test('updates never create missing installs, downgrade or replace a customized skill', t => {
  const opts = fixture(t);
  assert.throws(() => install(['update', 'agents'], opts), /No matching/);
  const { entry } = install(['install', 'agents'], opts);
  assert.throws(() => install(['update', 'claude'], opts), /No matching/);
  setRelease(opts.source, '0.9.9');
  assert.throws(() => install(['update', 'agents'], opts), /Downgrade/);
  setRelease(opts.source, '1.2.0');
  writeFileSync(entry, 'my skill');
  assert.throws(() => install(['update', 'agents'], opts), /No matching/);
  assert.equal(readFileSync(entry, 'utf8'), 'my skill');
});

test('an interrupted download preserves the active version and releases the lock', t => {
  const opts = fixture(t);
  install(['install', 'claude'], opts);
  const execute = (_, args) => {
    if (args[0] === 'view') return '"2.0.0"';
    throw Error('offline');
  };
  assert.throws(() => install(['update', 'claude'], { home: opts.home, execute }), /offline/);
  assert.equal(install(['update', 'claude'], opts).status, 'up_to_date');
});
