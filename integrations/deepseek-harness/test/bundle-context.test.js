// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, realpath, rm, symlink, unlink, utimes, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, win32 } from 'node:path'
import test from 'node:test'
import { bundleFreshness, confirmBundle, observeConfiguration, samePath, selectBundle } from '../bundle-context.js'

const sourceTime = new Date('2025-01-01T00:00:00Z')
const configuredTime = new Date('2025-01-02T00:00:00Z')
const bundleTime = new Date('2025-01-03T00:00:00Z')
const editedTime = new Date('2025-01-04T00:00:00Z')

async function fixture(t) {
  const root = await realpath(await mkdtemp(join(tmpdir(), 'gsp-dsh-context-')))
  t.after(() => rm(root, { recursive: true, force: true }))
  const build = { dir: join(root, 'build'), description: { config_file: join(root, 'sdkconfig') } }
  await mkdir(build.dir)
  await mkdir(join(root, 'main'))
  const scene = join(root, 'main', 'settings.json')
  const cmake = join(root, 'main', 'CMakeLists.txt')
  const included = join(root, 'main', 'ui scenes.cmake')
  const gitMetadata = join(root, 'sdk', '.git')
  const graph = join(build.dir, 'build.ninja')
  const context = join(build.dir, 'settings_gsp.context.json')
  for (const file of [scene, cmake, included, build.description.config_file]) {
    await writeFile(file, '')
    await utimes(file, sourceTime, sourceTime)
  }
  await mkdir(gitMetadata, { recursive: true })
  await utimes(gitMetadata, sourceTime, sourceTime)
  await writeFile(context, JSON.stringify({ scenes: [scene] }))
  await utimes(context, bundleTime, bundleTime)
  await writeFile(graph, '')
  await utimes(graph, configuredTime, configuredTime)
  const bundle = { path: context, status: 'observed', scenes: [scene] }
  const project = { root, build, cache: { CMAKE_GENERATOR: 'Ninja', CMAKE_MAKE_PROGRAM: 'ninja' } }
  const report = { build_contract: { status: 'observed' }, contexts: [bundle] }

  const run = async (argv, cwd) => {
    assert.deepEqual(argv.slice(0, 4), ['ninja', '-t', 'query', 'build.ninja'])
    assert.equal(cwd, build.dir)
    return {
      code: 0, stdout: { text: [
        'build.ninja:', '  input: RERUN_CMAKE',
        '    | ' + cmake, '    | ' + included, '    | ' + gitMetadata,
        '  outputs:', '    ' + scene,
      ].join('\n') },
    }
  }
  return { project, report, bundle, run, scene, cmake, included, gitMetadata, graph }
}

test('uses the recorded Bundle configuration and permits edits to registered scenes', async t => {
  const f = await fixture(t)
  await utimes(f.scene, editedTime, editedTime)
  const result = await selectBundle(f.project, f.report, { run: f.run })
  assert.equal(result.freshness.status, 'untracked')
  await confirmBundle(f.project, result)

  await writeFile(f.bundle.path, '{}')
  await assert.rejects(confirmBundle(f.project, result), { code: 'bundle_context_changed' })
})

test('permits a newer SDK metadata directory in the Ninja configuration inputs', async t => {
  const f = await fixture(t)
  await utimes(f.gitMetadata, editedTime, editedTime)
  const selected = await selectBundle(f.project, f.report, { run: f.run })
  assert.equal(selected.freshness.status, 'untracked')
  await confirmBundle(f.project, selected)
})

test('rejects edits to CMake include files and sdkconfig before reconfiguration', async t => {
  const f = await fixture(t)
  await utimes(f.included, editedTime, editedTime)
  await assert.rejects(selectBundle(f.project, f.report, { run: f.run }), {
    code: 'stale_bundle_context',
    details: { bundle: f.bundle.path, freshness: {
      status: 'stale',
      reason: 'A project configuration input changed after the recorded build.',
      file: f.included,
    } },
  })
  await utimes(f.included, sourceTime, sourceTime)
  await utimes(f.project.build.description.config_file, editedTime, editedTime)
  const observed = await observeConfiguration(f.project, f.run)
  assert.equal((await bundleFreshness(f.project, f.bundle, observed)).file, f.project.build.description.config_file)
  await utimes(f.project.build.description.config_file, sourceTime, sourceTime)
  await unlink(f.included)
  assert.equal((await bundleFreshness(f.project, f.bundle, observed)).file, f.included)
})

test('checks known configuration files when Ninja metadata is unavailable', async t => {
  const f = await fixture(t)
  const unavailable = async () => ({ code: 1 })
  assert.equal((await selectBundle(f.project, f.report, { run: unavailable })).freshness.status, 'untracked')
  await utimes(f.cmake, editedTime, editedTime)
  await assert.rejects(selectBundle(f.project, f.report, { run: unavailable }), { code: 'stale_bundle_context' })
})

test('distinguishes a newer graph from a rebuilt Bundle and catches concurrent reconfiguration', async t => {
  const f = await fixture(t)
  const selected = await selectBundle(f.project, f.report, { run: f.run })
  await utimes(f.graph, editedTime, editedTime)
  await assert.rejects(confirmBundle(f.project, selected), { code: 'stale_bundle_context' })
  const newerGraph = await selectBundle(f.project, f.report, { run: f.run })
  assert.equal(newerGraph.freshness.status, 'untracked')
  assert.match(newerGraph.freshness.reason, /newer build graph/)
})

test('rejects a reconfigured Bundle until the snapshot reflects the changed project settings', async t => {
  const f = await fixture(t)
  const reconfiguredTime = new Date('2025-01-05T00:00:00Z')
  for (const input of [f.cmake, f.included, f.project.build.description.config_file]) {
    await utimes(input, editedTime, editedTime)
    await utimes(f.graph, reconfiguredTime, reconfiguredTime)
    await assert.rejects(selectBundle(f.project, f.report, { run: f.run }), {
      code: 'stale_bundle_context',
      details: { bundle: f.bundle.path, freshness: {
        status: 'stale',
        reason: 'A project configuration input changed after the recorded build.',
        file: input,
      } },
    })
    await utimes(input, sourceTime, sourceTime)
  }
  await utimes(f.bundle.path, reconfiguredTime, reconfiguredTime)
  assert.equal((await selectBundle(f.project, f.report, { run: f.run })).freshness.status, 'untracked')
})

test('rejects a previous scene that was removed from the reconfigured Bundle rule', async t => {
  const f = await fixture(t)
  await utimes(f.graph, editedTime, editedTime)
  const changedScene = join(f.project.root, 'main', 'new.json')
  const run = async (argv, cwd) => {
    assert.equal(argv[4], 'settings_gsp.context.json')
    const result = await f.run(argv, cwd)
    result.stdout.text += '\nsettings_gsp.context.json:\n  input: CUSTOM_COMMAND\n    ' +
      changedScene + '\n  outputs:\n'
    return result
  }
  await assert.rejects(selectBundle(f.project, f.report, { run }), { code: 'stale_bundle_context' })
})

test('selects the Bundle for a registered scene and reports ambiguous registration', async t => {
  const f = await fixture(t)
  const unrelated = { path: join(f.project.build.dir, 'other.context.json'), status: 'pending', scenes: [] }
  const multiple = { ...f.report, contexts: [unrelated, f.bundle] }
  assert.equal(await selectBundle(f.project, multiple, { scene: join(f.project.root, 'main', 'new.json') }), null)
  assert.equal((await selectBundle(f.project, multiple, { scene: f.scene })).bundle, f.bundle)
  unrelated.scenes = [f.scene]
  await assert.rejects(selectBundle(f.project, multiple, { scene: f.scene }), { code: 'bundle_selection_required' })
  assert.equal((await selectBundle(f.project, multiple, { requested: f.bundle.path, scene: f.scene })).bundle, f.bundle)
})

test('normalizes Windows drive, separator and case aliases without crossing drives', () => {
  const reported = 'C:/工作区/Showcase/build/bundle.context.json'
  assert.ok(samePath(reported, 'c:\\工作区\\showcase\\build\\bundle.context.json', win32))
  assert.ok(!samePath(reported, 'D:/工作区/Showcase/build/bundle.context.json', win32))
})

test('selects a reported Bundle through a local path alias', { skip: process.platform === 'win32' }, async t => {
  const f = await fixture(t)
  const alias = join(f.project.root, 'bundle alias.json')
  await symlink(f.bundle.path, alias)
  assert.equal((await selectBundle(f.project, f.report, { requested: alias })).bundle, f.bundle)
})
