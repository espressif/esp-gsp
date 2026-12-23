// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import assert from 'node:assert/strict'
import { spawn, spawnSync } from 'node:child_process'
import { mkdir, mkdtemp, readFile, readdir, realpath, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createInterface } from 'node:readline'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

async function connect(t, root, env = {}, flags = []) {
  const server = spawn(process.execPath, [fileURLToPath(new URL('./server.js', import.meta.url)), '--workspace', root, ...flags], {
    env: { ...process.env, ...env }, stdio: ['pipe', 'pipe', 'inherit'],
  })
  const lines = createInterface({ input: server.stdout })[Symbol.asyncIterator]()
  t.after(() => { server.stdin.end(); server.kill() })
  let id = 0
  async function rpc(method, params) {
    server.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: ++id, method, params }) + '\n')
    const response = JSON.parse((await lines.next()).value)
    assert.equal(response.id, id)
    assert.equal(response.error, undefined)
    return response.result
  }
  const { capabilities } = await rpc('initialize', {
    protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'test', version: '1' },
  })
  server.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
  const call = (name, args) => rpc('tools/call', { name, arguments: args })
  return { rpc, call, capabilities }
}

test('gsp-check returns guidance on request without running project tools', async t => {
  const root = await realpath(await mkdtemp(join(tmpdir(), 'gsp guide-')))
  t.after(() => rm(root, { recursive: true, force: true }))
  assert.equal((await connect(t, root)).capabilities.prompts, undefined)
  const { rpc, capabilities } = await connect(t, root, {}, ['--prompts'])
  assert.ok(capabilities.prompts)
  const { prompts } = await rpc('prompts/list', {})
  const prompt = prompts.find(entry => entry.name === 'gsp-check')
  assert.deepEqual(prompt.arguments.map(arg => arg.name), ['task'])
  const task = '预览场景 "home"'
  const { messages } = await rpc('prompts/get', { name: prompt.name, arguments: { task } })
  const [{ role, content }] = messages
  assert.equal(role, 'user')
  assert.equal(content.type, 'text')
  assert.ok(content.text.endsWith(task))
  const { tools } = await rpc('tools/list', {})
  for (const tool of tools) assert.ok(content.text.includes(tool.name))
  assert.deepEqual(await readdir(root), [])
})

test('precompiled preview recommendations work over stdio and never request a tap', { timeout: 15000 }, async t => {
  const root = await realpath(await mkdtemp(join(tmpdir(), 'gsp mcp-')))
  t.after(() => rm(root, { recursive: true, force: true }))
  const save = (name, data) => writeFile(join(root, name), JSON.stringify(data))
  await save('delivery.json', { schema_version: 1, kind: 'precompiled', deployable: true, bundleHash: '0'.repeat(64) })
  await save('firmware-context.json', {})
  await mkdir(join(root, 'output'))
  await save('output/bundle.gspb', {})
  await save('output/bundle.api.json', {})

  // The mismatched delivery must be rejected before the simulator starts.
  const { rpc, call } = await connect(t, root, { GSP_SIM_EXECUTABLE: join(root, 'unused') })
  const context = (await call('gsp_project_context', {})).structuredContent
  assert.equal(context.compiler.status, 'not_required')
  const { next_call } = (await call('gsp_verify', { budget_flash_bytes: 1024 })).structuredContent
  assert.equal(next_call.arguments.mode, 'preview')
  assert.equal(next_call.arguments.budget_flash_bytes, 1024)
  assert.equal((await rpc('tools/call', next_call)).structuredContent.code, 'studio_delivery_mismatch')
  const wrong = await call(next_call.name, { ...next_call.arguments, scene: 'missing.json' })
  assert.equal(wrong.isError, true)
  assert.match(wrong.content[0].text, /scene/)
  const mixed = await call(next_call.name, { ...next_call.arguments, object: 'button', callback: 'tapped' })
  assert.equal(mixed.structuredContent.code, 'preview_inputs')
  assert.equal((await call(next_call.name, {})).structuredContent.code, 'interaction_inputs_required')
})

test('query defaults to widget cards unless a guide budget is supplied over stdio', { timeout: 15000 }, async t => {
  const root = await realpath(await mkdtemp(join(tmpdir(), 'gsp query-')))
  t.after(() => rm(root, { recursive: true, force: true }))
  await mkdir(join(root, 'scenes'))
  await writeFile(join(root, '.gspc_version'), '0.14.0')
  // Use Node as a portable compiler fixture. Each command is a script in the project.
  await writeFile(join(root, 'compatibility'), 'console.log(JSON.stringify({ gspc_version: "0.14.0" }))')
  await writeFile(join(root, 'cards'), 'console.log(JSON.stringify({ guide: process.argv.includes("--guide") }))')
  const { call } = await connect(t, root, { GSPC_EXECUTABLE: process.execPath })
  const lookup = async args => (await call('gsp_query', { query: 'button', ...args })).structuredContent
  assert.equal((await lookup({})).result.guide, false)
  assert.equal((await lookup({ mode: 'guide' })).result.guide, true)
  assert.equal((await lookup({ recipe_budget_bytes: 256 })).result.guide, true)
  assert.equal((await lookup({ mode: 'widget', recipe_budget_bytes: 256 })).code, 'invalid_recipe_budget')
})

test('a missing PATH probe reaches the pinned Python fallback over stdio', { timeout: 15000 }, async t => {
  const root = await realpath(await mkdtemp(join(tmpdir(), 'gsp pinned-')))
  t.after(() => rm(root, { recursive: true, force: true }))
  await mkdir(join(root, 'scenes'))
  await writeFile(join(root, '.gspc_version'), '0.14.0')
  await mkdir(join(root, 'build'))
  // Use a known non-Python executable so the probe reaches the fallback without fetching a compiler.
  await writeFile(join(root, 'build', 'CMakeCache.txt'),
    `CMAKE_HOME_DIRECTORY:INTERNAL=${root}\nPYTHON:FILEPATH=${process.execPath}\n`)
  const { call } = await connect(t, root, { PATH: root, GSPC_EXECUTABLE: '', GSP_TOOLS_DIR: '', IDF_PYTHON_ENV_PATH: '' })
  const { compiler } = (await call('gsp_project_context', {})).structuredContent
  assert.equal(compiler.source, 'esp-gsp-tools')
  assert.equal(compiler.expected_version, '0.14.0')
})

test('config prints host paths as arguments without importing unrelated environment variables', async t => {
  const dir = await mkdtemp(join(tmpdir(), "GSP 屏幕 '"))
  t.after(() => rm(dir, { recursive: true, force: true }))
  const script = fileURLToPath(new URL('./config.js', import.meta.url))
  const invoke = (...args) => spawnSync(process.execPath, [script, '--workspace', dir, ...args], {
    encoding: 'utf8', env: { ...process.env, EXTRA_SETTING: 'private-value' },
  })
  const command = process.execPath
  const args = [fileURLToPath(new URL('./server.js', import.meta.url)), '--workspace', await realpath(dir)]
  const exe = await realpath(command)
  const env = { GSPC_EXECUTABLE: exe, GSP_SIM_EXECUTABLE: exe }
  const server = { command, args, env }
  const local = { esp_gsp: { type: 'local', command: [command, ...args], environment: env } }
  const optedIn = JSON.parse(invoke('--prompts').stdout)
  assert.deepEqual(optedIn.mcpServers.esp_gsp.args, [...args, '--prompts'])
  const config = format => {
    const r = invoke('--gspc', exe, '--sim', exe, '--format', format)
    assert.equal(r.status, 0, r.stderr)
    assert.ok(!r.stdout.includes('private-value'))
    return ['codex', 'vibe'].includes(format) ? r.stdout : JSON.parse(r.stdout)
  }
  assert.deepEqual(JSON.parse(invoke().stdout).mcpServers.esp_gsp, { ...server, env: {} })
  assert.deepEqual(config('mcpServers').mcpServers.esp_gsp, server)
  assert.deepEqual(config('openclaw'), { mcp: { servers: { esp_gsp: server } } })
  assert.deepEqual(config('copilot').mcpServers.esp_gsp, { ...server, type: 'stdio', tools: ['*'] })
  assert.deepEqual(config('zed').context_servers.esp_gsp, server)
  assert.deepEqual(config('vscode-legacy').servers.esp_gsp, { ...server, type: 'stdio' })
  assert.deepEqual(config('opencode').mcp, local)
  assert.deepEqual(config('opencode-v2').mcp.servers, local)
  const codex = config('codex')
  assert.ok(codex.includes(`args = ${JSON.stringify(args)}`))
  assert.equal(config('vibe'), codex.replace('[mcp_servers.esp_gsp]',
    '[[mcp_servers]]\nname = "esp_gsp"\ntransport = "stdio"'))
  for (const invalid of [['--format', 'unknown'], ['--gspc', dir], ['--sim', join(dir, 'missing')]]) {
    const r = invoke(...invalid)
    assert.equal(r.status, 1)
    assert.equal(r.stdout, '')
  }
})

test('Agent Plugins uses the same workspace and skill without replacing existing files', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'GSP 工程 '))
  t.after(() => rm(dir, { recursive: true, force: true }))
  const script = fileURLToPath(new URL('./config.js', import.meta.url))
  const dest = join(dir, 'local plugin')
  const generate = (...args) => spawnSync(process.execPath, [script, '--workspace', dir, '--plugin-dir', dest, ...args],
    { encoding: 'utf8' })
  const manifest = async file => JSON.parse(await readFile(join(dest, file), 'utf8'))
  assert.equal(generate('--format', 'mcpServers').status, 1)
  const result = generate('--sim', process.execPath)
  assert.equal(result.status, 0, result.stderr)
  assert.equal(result.stdout.trim(), dest)
  const schemas = 'https://agent-plugins.org/schemas/1.0.0/'
  const plugin = await manifest('plugin.json')
  assert.equal(plugin.$schema, schemas + 'plugin.schema.json')
  assert.equal(plugin.version, JSON.parse(await readFile(new URL('./package.json', import.meta.url))).version)
  assert.equal(plugin.name, 'esp-gsp')
  assert.deepEqual(await manifest('mcp.json'), {
    $schema: schemas + 'mcp.schema.json',
    mcpServers: { esp_gsp: { type: 'stdio', command: 'node',
      args: [fileURLToPath(new URL('./server.js', import.meta.url)), '--workspace', await realpath(dir)],
      env: { GSP_SIM_EXECUTABLE: await realpath(process.execPath) } } },
  })
  const skill = 'skills/esp-gsp-ui'
  const body = await readFile(join(dest, skill, 'SKILL.md'), 'utf8')
  const references = new Set([...body.matchAll(/\((references\/[\w-]+\.md)\)/g)].map(m => m[1]))
  const files = ['LICENSE', skill + '/SKILL.md', skill + '/agents/openai.yaml',
    ...Array.from(references, file => skill + '/' + file)]
  for (const file of files) {
    assert.deepEqual(await readFile(join(dest, file)), await readFile(new URL('../../' + file, import.meta.url)))
  }
  assert.deepEqual((await readdir(join(dest, skill, 'references'))).sort(),
    Array.from(references, file => file.slice('references/'.length)).sort())
  await writeFile(join(dest, 'mcp.json'), 'user settings')
  assert.equal(generate().status, 1)
  assert.equal(await readFile(join(dest, 'mcp.json'), 'utf8'), 'user settings')
})
