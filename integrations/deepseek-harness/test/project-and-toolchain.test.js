// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { mkdir, mkdtemp, realpath, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { promisify } from 'node:util'
import test from 'node:test'
import { resolveProject, scenePath } from '../project.js'
import { executor, resolveCompiler } from '../toolchain.js'

const execFileAsync = promisify(execFile)

async function fixture(t) {
  const root = await realpath(await mkdtemp(join(tmpdir(), 'gsp-dsh-test-')))
  t.after(() => rm(root, { recursive: true, force: true }))
  return root
}

async function app(workspace, name, version) {
  const root = join(workspace, name)
  const component = join(root, 'managed_components', 'espressif__esp-gsp')
  await mkdir(join(component, 'cmake'), { recursive: true })
  await writeFile(join(root, 'CMakeLists.txt'), 'include($ENV{IDF_PATH}/tools/cmake/project.cmake)\nproject(example)\n')
  await writeFile(join(component, 'cmake', 'gsp_toolchain.cmake'), '')
  await writeFile(join(component, '.gspc_version'), version)
  return { root, component }
}

function clearCompilerEnvironment(t) {
  for (const key of ['GSPC_EXECUTABLE', 'GSP_TOOLS_DIR']) {
    const previous = process.env[key]
    delete process.env[key]
    t.after(() => {
      if (previous !== undefined) process.env[key] = previous
    })
  }
}

test('selects the current application and requires a choice at a multi-project root', async t => {
  const workspace = await fixture(t)
  const first = await app(workspace, 'first app', '0.12.0')
  const second = await app(workspace, 'second app', '0.13.0')
  const src = join(second.root, 'src')
  await mkdir(src)

  await assert.rejects(resolveProject(workspace, workspace, {}), { code: 'project_selection_required' })
  assert.equal((await resolveProject(src, workspace, {})).component, second.component)
  assert.equal((await resolveProject(workspace, workspace, { project: 'first app' })).root, first.root)
})

test('trusts the configured component and compiler only for the owning build', async t => {
  const workspace = await fixture(t)
  const first = await app(workspace, 'one', '0.12.0')
  const second = await app(workspace, 'two', '0.13.0')
  const build = join(workspace, 'custom-build')
  const override = join(workspace, 'tools with spaces', 'gspc')
  await mkdir(build)
  await writeFile(join(build, 'project_description.json'), JSON.stringify({
    project_path: first.root,
    build_dir: build,
    build_component_paths: [first.component],
  }))
  await writeFile(join(build, 'CMakeCache.txt'), 'GSPC_EXECUTABLE:FILEPATH=' + override + '\n')

  const selected = await resolveProject(first.root, workspace, { build_dir: build })
  assert.equal(selected.build.status, 'present')
  assert.equal(selected.cache.GSPC_EXECUTABLE, override)
  const wrong = await resolveProject(second.root, workspace, { build_dir: build })
  assert.equal(wrong.build.status, 'stale')
  assert.equal(wrong.cache.GSPC_EXECUTABLE, undefined)
  assert.equal(wrong.component, second.component)
})

test('rejects a scene outside the current workspace', async t => {
  const workspace = await fixture(t)
  const other = await fixture(t)
  const project = await app(workspace, 'project', '0.12.0')
  const scene = join(other, 'scene.json')
  await writeFile(scene, '{}')
  const selected = await resolveProject(project.root, workspace, {})
  await assert.rejects(scenePath(selected, scene), { code: 'workspace_path' })
})

test('resolves the owning version through esp-gsp-tools when PATH has another version', async t => {
  const workspace = await fixture(t)
  const target = await app(workspace, 'app', '0.12.0')
  const project = await resolveProject(target.root, workspace, {})
  clearCompilerEnvironment(t)
  const calls = []
  const run = async argv => {
    calls.push(argv)
    const output = argv[0] === 'gspc'
      ? 'gspc 0.13.0'
      : '{"gspc_version":"0.12.0","build_commit":"release"}'
    return { code: 0, stdout: { text: output, truncated: false }, stderr: '' }
  }
  const compiler = await resolveCompiler(project, run)
  assert.equal(compiler.info.version, '0.12.0')
  assert.equal(compiler.info.source, 'esp-gsp-tools')
  assert.deepEqual(calls[1].slice(1), ['-m', 'gsp.execute', '--version', '0.12.0', 'gspc', 'compatibility'])
})

test('uses the offline compiler selected by the application build', async t => {
  clearCompilerEnvironment(t)
  const workspace = await fixture(t)
  const { root, component } = await app(workspace, 'panel app', '0.13.0')
  const dir = join(workspace, 'custom-build')
  const offline = join(root, 'offline tools', 'bin', process.platform === 'win32' ? 'gspc.exe' : 'gspc')
  await mkdir(dir)
  await mkdir(join(root, 'offline tools', 'bin'), { recursive: true })
  await writeFile(offline, '')
  await writeFile(join(dir, 'project_description.json'), JSON.stringify({
    project_path: root, build_dir: dir, build_component_paths: [component],
  }))
  await writeFile(join(dir, 'CMakeCache.txt'), 'GSP_TOOLS_DIR:PATH=offline tools\n')
  const project = await resolveProject(root, workspace, { build_dir: dir })
  let version = '0.13.0'
  const run = async argv => {
    assert.deepEqual(argv, [offline, 'compatibility'])
    return { code: 0, stdout: { text: JSON.stringify({ gspc_version: version }) }, stderr: '' }
  }
  assert.equal((await resolveCompiler(project, run)).info.source, 'gsp-tools-dir')
  version = '0.12.0'
  await assert.rejects(resolveCompiler(project, run), { code: 'compiler_version_mismatch' })
  project.cache.GSP_TOOLS_DIR = 'missing'
  await assert.rejects(resolveCompiler(project, run), { code: 'offline_compiler_missing' })
})

test('preserves argument boundaries and the session sandbox policy', { skip: process.platform === 'win32' }, async () => {
  const session = {}
  const policy = { mode: 'workspace-write' }
  const signal = new AbortController().signal
  const ctx = {
    get(name) {
      assert.equal(name, 'sandboxPolicy')
      return { resolve: input => {
        assert.equal(input.session, session)
        return policy
      } }
    },
    shell: {
      sandboxMode: 'workspace-write',
      resolve(spec) { return spec },
      async execute(spec) {
        assert.equal(spec.sandboxPolicy, policy)
        assert.equal(spec.signal, signal)
        const result = await execFileAsync('bash', ['-c', spec.command], { cwd: spec.workdir })
        return { result: async () => ({
          exitCode: 0,
          stdout: { text: result.stdout, truncated: false },
          stderr: { text: result.stderr },
        }) }
      },
    },
  }
  const args = ['space and single quote', "one'two", '$(printf expanded)']
  const run = executor(ctx, { agent: { session }, signal })
  const result = await run([process.execPath, '-e', 'console.log(JSON.stringify(process.argv.slice(1)))', '--', ...args], process.cwd())
  assert.deepEqual(JSON.parse(result.stdout.text), args)
})
