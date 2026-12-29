#!/usr/bin/env node
/** Explicit install and update commands. No lifecycle hooks or Python setup. */
import {
  cpSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, realpathSync,
  renameSync, rmdirSync, rmSync, writeFileSync,
} from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const market = 'easyslides-npm';
const plugin = 'easyslides@' + market;
const usage = 'Usage: easyslides install|update codex|qoder|claude|agents|--skills-dir <directory>';
const marker = '.easyslides-install-v1';
const json = path => JSON.parse(readFileSync(path, 'utf8'));
const present = path => lstatSync(path, { throwIfNoEntry: false });
const here = fileURLToPath(import.meta.url);

function run(command, args, cwd, timeout = 20000) {
  const opts = { cwd, timeout, windowsHide: true, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] };
  let result = spawnSync(command, args, opts);
  // npm and npm-installed CLIs may only have .cmd shims. All command tokens
  // here are constants; even the marketplace path is passed through cwd.
  if (process.platform === 'win32' && ['ENOENT', 'EINVAL'].includes(result.error?.code)) {
    const shim = spawnSync('where.exe', [command + '.cmd'], opts);
    if (shim.status !== 0) throw result.error;
    if (![command, ...args].every(arg => /^[a-z0-9@=.-]+$/i.test(arg))) throw Error('Invalid command');
    result = spawnSync('cmd.exe', ['/d', '/c', command + '.cmd', ...args], opts);
  }
  if (result.error) throw result.error;
  if (result.status !== 0) {
    const reason = (result.stderr || result.stdout || '').trim().split(/\r?\n/).slice(0, 2).join(' ');
    throw Error(command + ' ' + args[0] + ' failed: ' + reason.slice(0, 350));
  }
  return result.stdout;
}

function checkRuntime(root) {
  const bundle = json(join(root, 'bundle_manifest.json'));
  const manifest = json(join(root, '.codex-plugin', 'plugin.json'));
  const policy = json(join(root, 'templates', 'template_policy.json'));
  const ids = policy.official_template_ids;
  if (bundle.schema_version !== 'easyslides.plugin_bundle.v1' || bundle.status !== 'pass'
      || bundle.plugin !== 'easyslides' || manifest.name !== 'easyslides' || !manifest.version
      || !Array.isArray(ids) || ids.length !== 8 || new Set(ids).size !== 8 || !ids.includes('academic_general')
      || !ids.every(id => /^[a-z][a-z0-9_]*$/.test(id) && bundle.layouts.includes(id))) {
    throw Error('Invalid EasySlides runtime or template policy');
  }
  const files = ['SKILL.md', 'scripts/easyslides.py', 'requirements.txt', 'workflows/routing.md',
    'references/default-academic-template.md', 'skills/easyslides/SKILL.md',
    'skills/easyslides-distill/SKILL.md', 'skills/easyslides-clarify/SKILL.md',
    ...ids.map(id => 'templates/layouts/' + id + '/layouts.json')];
  if (bundle.skills?.includes('video')) files.push('skills/video/SKILL.md');
  for (const file of files) {
    if (!present(join(root, file))?.isFile()) throw Error('Incomplete EasySlides runtime: ' + file);
  }
  return manifest.version;
}

// npx may evict its cache. Keep one physical, host-independent runtime outside it.
function managedRuntime(base) {
  const runtime = join(base, 'runtime');
  if (!present(base)?.isDirectory() || !present(runtime)?.isDirectory()
      || !present(join(base, marker))?.isFile()) {
    throw Error('Unmanaged install directory, preserved: ' + base);
  }
  const version = checkRuntime(runtime);
  if (readFileSync(join(base, marker), 'utf8').trim() !== version) throw Error('Runtime version mismatch');
  return { runtime, version };
}

function ensureRuntime(base, source, execute, release = 'latest') {
  if (present(base)) return managedRuntime(base);
  const runtime = join(base, 'runtime');
  const parent = dirname(base);
  mkdirSync(parent, { recursive: true });
  const temp = mkdtempSync(join(parent, 'setup-'));
  try {
    const staged = join(temp, 'agent');
    const dest = join(staged, 'runtime');
    mkdirSync(staged);
    if (source) {
      checkRuntime(source);
      cpSync(source, dest, { recursive: true, filter(file) {
        if (lstatSync(file).isSymbolicLink()) throw Error('Linked file in runtime');
        return true;
      } });
    } else {
      // Standalone download also works with releases predating the npx command.
      execute('npm', ['install', 'easyslides@' + release, '--prefix=.', '--ignore-scripts',
        '--no-audit', '--no-fund', '--no-package-lock', '--no-save', '--fetch-retries=1',
        '--fetch-timeout=60000', '--fetch-retry-mintimeout=1000'], temp, 135000);
      renameSync(join(temp, 'node_modules', 'easyslides', 'runtime'), dest);
    }
    const version = checkRuntime(dest);
    writeFileSync(join(staged, marker), version + '\n', { flag: 'wx' });
    renameSync(staged, base);
    return { runtime, version };
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
}

function codexList(execute, cwd, scoped = false) {
  const args = ['plugin', 'list', ...(scoped ? ['--marketplace', market] : []), '--json'];
  const rows = JSON.parse(execute('codex', args, cwd)).installed;
  if (!Array.isArray(rows)) throw Error('Unrecognized Codex plugin list');
  return rows.find(row => row.name === 'easyslides' && row.installed);
}

function existingPlugin(row) {
  if (!row.enabled) throw Error('EasySlides is installed but disabled. Enable it in Codex.');
  return { status: 'already_installed', mode: 'codex-plugin', version: row.version, plugin: row.pluginId };
}

function marketplaceFile(base, create) {
  const directory = join(base, '.agents', 'plugins');
  const path = join(directory, 'marketplace.json');
  const entry = { name: market, interface: { displayName: 'EasySlides (npm)' }, plugins: [
    { name: 'easyslides', source: { source: 'local', path: './runtime' },
      policy: { installation: 'AVAILABLE', authentication: 'ON_INSTALL' }, category: 'Productivity' },
  ] };
  if (create) {
    mkdirSync(directory, { recursive: true });
    if (!present(path)) writeFileSync(path, JSON.stringify(entry, null, 2) + '\n', { flag: 'wx' });
  }
  if (!present(path)?.isFile() || JSON.stringify(json(path)) !== JSON.stringify(entry)) {
    throw Error('Local marketplace was modified, preserved: ' + path);
  }
}

function registerCodex(base, execute, version) {
  marketplaceFile(base, true);
  const added = JSON.parse(execute('codex', ['plugin', 'marketplace', 'add', '.', '--json'], base));
  if (added.marketplaceName !== market || realpathSync(added.installedRoot) !== realpathSync(base)) {
    throw Error('Unexpected Codex marketplace location');
  }
  activateCodex(base, execute, version);
  return { status: 'installed', mode: 'codex-plugin', version, plugin };
}

function activateCodex(base, execute, version) {
  const addedPlugin = JSON.parse(execute('codex', ['plugin', 'add', plugin, '--json'], base, 60000));
  const row = codexList(execute, base, true);
  if (addedPlugin.pluginId !== plugin || row?.pluginId !== plugin || !row.enabled
      || row.version !== version || checkRuntime(addedPlugin.installedPath) !== version) {
    throw Error('Codex could not verify the enabled EasySlides plugin');
  }
}

function skillText(runtime, qoder) {
  const guide = join(runtime, 'skills', 'easyslides', 'SKILL.md');
  const front = readFileSync(guide, 'utf8').match(/^---\r?\n[\s\S]+?\r?\n---\r?\n/);
  if (!front) throw Error('Missing EasySlides skill metadata');
  return front[0] + '\n# EasySlides\n\n' +
    'For installation only, report this entry and stop. Do not run production checks.\n' +
    'EasySlides runtime root: ' + JSON.stringify(runtime) + '\n' +
    'For presentation tasks read ' + JSON.stringify(guide) + ' and follow its instructions. ' +
    'Resolve its relative paths from that file. Keep projects outside the runtime.\n' +
    (qoder ? 'Use references/qoder.md in the runtime for Qoder host tools.\n' : '');
}

// A second host can still have an older description after a shared runtime
// update. Recognize its stable pointer, but never rewrite customized metadata.
function skillEntry(entry, runtime, qoder) {
  if (!present(dirname(entry))?.isDirectory() || !present(entry)?.isFile()) return;
  const actual = readFileSync(entry, 'utf8');
  const expected = skillText(runtime, qoder);
  if (actual === expected) return { actual, exact: true };
  const header = /^---\r?\nname: easyslides\r?\n[\s\S]*?\r?\n---\r?\n/;
  if (header.test(actual) && actual.replace(header, '') === expected.replace(header, '')) {
    return { actual, exact: false };
  }
}

function versionParts(value) {
  if (typeof value !== 'string' || !/^\d+\.\d+\.\d+$/.test(value)) throw Error('Expected a stable EasySlides version');
  return value.split('.').map(Number);
}

function compareVersions(a, b) {
  const left = versionParts(a);
  const right = versionParts(b);
  return left[0] - right[0] || left[1] - right[1] || left[2] - right[2];
}

function update({ base, host, entry, source, execute }) {
  const unmanaged = 'No matching managed installation. Keep existing files and follow AGENT_UPDATE.md for the original installation method.';
  if (!present(base)) throw Error(unmanaged);
  const parent = dirname(base);
  const lock = join(parent, '.update-lock');
  mkdirSync(lock);
  try {
    const { runtime, version: installed } = managedRuntime(base);
    const qoder = host === 'qoder';
    const skill = skillEntry(entry, runtime, qoder);
    let row;
    const hasMarket = present(join(base, '.agents', 'plugins', 'marketplace.json'));
    if (host === 'codex' && hasMarket) {
      if (present(dirname(entry)) && !skill) throw Error(unmanaged);
      marketplaceFile(base, false);
      row = codexList(execute, base, true);
      if (row?.pluginId !== plugin || row.source?.source !== 'local'
          || realpathSync(row.source.path) !== realpathSync(runtime)) throw Error(unmanaged);
      existingPlugin(row);
    } else if (!skill) {
      throw Error(unmanaged);
    }
    const previousVersion = row ? row.version : installed;
    const version = source ? checkRuntime(source) : JSON.parse(execute('npm',
      ['view', 'easyslides@latest', 'version', '--json', '--prefer-online',
        '--fetch-retries=0', '--fetch-timeout=12000'], base));
    const runtimeChange = compareVersions(version, installed);
    const hostChange = compareVersions(version, previousVersion);
    const result = { previousVersion, version, ...(row ? { mode: 'codex-plugin', plugin } : { mode: 'skill', entry }) };
    if (runtimeChange < 0 || hostChange < 0) throw Error('Local EasySlides is newer than the registry. Downgrade refused.');
    if (!runtimeChange && !hostChange) return { status: 'up_to_date', ...result };

    // Keep the old files until both the runtime and the selected host verify.
    const stage = mkdtempSync(join(parent, 'update-'));
    let backup;
    const undo = [];
    let activationAttempted = false;
    try {
      if (runtimeChange) {
        const next = join(stage, 'agent');
        const candidate = ensureRuntime(next, source, execute, version);
        if (candidate.version !== version) throw Error('Downloaded version differs from the requested release');
        if (skill) skillText(candidate.runtime, qoder);
        backup = mkdtempSync(join(parent, 'backup-' + installed + '-'));
        for (const item of ['runtime', marker]) {
          const active = join(base, item);
          const saved = join(backup, item);
          const fresh = join(next, item);
          renameSync(active, saved);
          undo.push(() => renameSync(saved, active));
          renameSync(fresh, active);
          undo.push(() => renameSync(active, fresh));
        }
        if (managedRuntime(base).version !== version) throw Error('Runtime switch failed');
        if (skill?.exact && skill.actual !== skillText(runtime, qoder)) {
          const saved = join(backup, 'SKILL.md');
          if (readFileSync(entry, 'utf8') !== skill.actual) throw Error('Skill was changed during update');
          writeFileSync(saved, skill.actual, { flag: 'wx' });
          undo.push(() => writeFileSync(entry, skill.actual));
          writeFileSync(entry, skillText(runtime, qoder));
        }
      }
      if (row) {
        activationAttempted = true;
        activateCodex(base, execute, version);
      } else if (!skillEntry(entry, runtime, qoder)) {
        throw Error('Could not verify the EasySlides skill');
      }
      return { status: 'updated', ...result, backup };
    } catch (error) {
      try {
        for (const restore of undo.reverse()) restore();
        if (activationAttempted && backup) activateCodex(base, execute, installed);
      } catch (restoreError) {
        throw Error('Update failed and rollback needs review. Backup: ' + backup + '. ' + restoreError.message);
      }
      throw error;
    } finally {
      rmSync(stage, { recursive: true, force: true });
    }
  } finally {
    rmdirSync(lock);
  }
}

export function install(args, { home = homedir(), source, execute = run } = {}) {
  const [action, host, directory] = args;
  const roots = { agents: '.agents', codex: '.agents', claude: '.claude', qoder: '.qoder' };
  const custom = host === '--skills-dir';
  if (!['install', 'update'].includes(action) || (custom ? !directory || args.length !== 3
      : !Object.hasOwn(roots, host) || args.length !== 2)) throw Error(usage);
  const base = join(home, '.easyslides', 'agent');
  const skills = custom ? resolve(directory) : join(home, roots[host], 'skills');
  const target = join(skills, 'easyslides');
  const entry = join(target, 'SKILL.md');
  if (action === 'update') return update({ base, host, entry, source, execute });
  let native = false;
  if (host === 'codex') {
    let help;
    try { help = execute('codex', ['plugin', '--help'], home); }
    catch (error) {
      if (error.code !== 'ENOENT' && !/unrecognized subcommand|not a command/i.test(error.message)) throw error;
    }
    native = /\bmarketplace\b/.test(help || '') && /\badd\b/.test(help);
    if (native) {
      const row = codexList(execute, home);
      if (row) return existingPlugin(row);
    }
  }
  if (present(target)) {
    const runtime = join(base, 'runtime');
    if (present(join(base, marker))?.isFile() && skillEntry(entry, runtime, host === 'qoder')) {
      return { status: 'already_installed', mode: 'skill', version: ensureRuntime(base, source, execute).version, entry };
    }
    throw Error('Existing skill preserved. Check for an earlier install: ' + target);
  }
  const { runtime, version } = ensureRuntime(base, source, execute);
  if (native) return registerCodex(base, execute, version);
  const text = skillText(runtime, host === 'qoder');
  mkdirSync(skills, { recursive: true });
  mkdirSync(target);
  writeFileSync(entry, text, { flag: 'wx' });
  return { status: 'installed', mode: 'skill', version, entry };
}

if (process.argv[1] && realpathSync(process.argv[1]) === here) {
  try {
    const args = process.argv.slice(2);
    if (args[0] === '--help') console.log(usage + '\nStandalone: node install.mjs bootstrap|update <same target>');
    else {
      const bundled = join(dirname(here), '..', 'runtime');
      const source = args[0] === 'install' ? bundled : undefined;
      if (args[0] === 'bootstrap') args[0] = 'install';
      console.log(JSON.stringify(install(args, { source })));
    }
  } catch (error) {
    console.error('EasySlides: ' + error.message.replace(/\s+/g, ' ').slice(0, 500));
    process.exitCode = 1;
  }
}
