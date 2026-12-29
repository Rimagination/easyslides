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

test('Codex uses native registration, verifies enabled status and reuses it', t => {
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
        return JSON.stringify({ ...row, installedPath: join(cwd, 'runtime') });
      default: assert.fail(args.join(' '));
    }
  };
  assert.equal(install(['install', 'codex'], opts).mode, 'codex-plugin');
  assert.equal(install(['install', 'codex'], opts).status, 'already_installed');
  assert.equal(added, 1);
  row.enabled = false;
  assert.throws(() => install(['install', 'codex'], opts), /disabled/);
  assert.equal(existsSync(join(opts.home, '.agents/skills/easyslides')), false);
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
