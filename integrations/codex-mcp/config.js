// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

// Generate a local connection. Never read or edit client settings.
import { accessSync, constants, copyFileSync, lstatSync, mkdirSync, readFileSync,
  realpathSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

const usage = 'node config.js --workspace DIR [--gspc FILE] [--sim FILE] [--prompts] [--format FORMAT | --plugin-dir NEW_DIR]\n' +
  'Formats: mcpServers (default), codex, copilot, openclaw, opencode, opencode-v2, vibe, zed, vscode-legacy\n' +
  'Use --prompts to offer the gsp-check template in supporting clients.\n' +
  'Use --plugin-dir to create a local skill and MCP plugin. Keep the source package in place.'

function localPath(input, option, directory = false) {
  if (!input) throw new Error(`Missing --${option}`)
  const path = realpathSync(input)
  const stats = statSync(path)
  if (directory ? !stats.isDirectory() : !stats.isFile()) {
    throw new Error(`--${option} must point to a ${directory ? 'directory' : 'file'}`)
  }
  accessSync(path, constants.X_OK)
  return path
}

function config({ workspace, gspc, sim, prompts, format = 'mcpServers' }) {
  const command = process.execPath
  const args = [fileURLToPath(new URL('./server.js', import.meta.url)),
    '--workspace', localPath(workspace, 'workspace', true)]
  if (prompts) args.push('--prompts')
  const env = {}
  if (gspc !== undefined) env.GSPC_EXECUTABLE = localPath(gspc, 'gspc')
  if (sim !== undefined) env.GSP_SIM_EXECUTABLE = localPath(sim, 'sim')
  const server = { command, args, env }
  switch (format) {
    case 'mcpServers': return { mcpServers: { esp_gsp: server } }
    case 'openclaw': return { mcp: { servers: { esp_gsp: server } } }
    case 'copilot': return { mcpServers: { esp_gsp: { type: 'stdio', ...server, tools: ['*'] } } }
    case 'zed': return { context_servers: { esp_gsp: server } }
    case 'vscode-legacy': return { servers: { esp_gsp: { type: 'stdio', ...server } } }
    case 'opencode':
    case 'opencode-v2': {
      const servers = { esp_gsp: { type: 'local', command: [command, ...args], environment: env } }
      return { mcp: format === 'opencode-v2' ? { servers } : servers }
    }
    case 'vibe':
    case 'codex': {
      const table = format === 'vibe'
        ? '[[mcp_servers]]\nname = "esp_gsp"\ntransport = "stdio"'
        : '[mcp_servers.esp_gsp]'
      const quote = value => JSON.stringify(value).replaceAll('\x7f', '\\u007f')
      return [table, `command = ${quote(command)}`, `args = ${quote(args)}`,
        ...Object.entries(env).map(([key, value]) => `env.${key} = ${quote(value)}`)].join('\n')
    }
    default: throw new Error(`Unknown format: ${format}`)
  }
}

function localPlugin(directory, { mcpServers }) {
  if (!directory) throw new Error('Missing --plugin-dir')
  const { args, env } = mcpServers.esp_gsp
  if ([...args, ...Object.values(env)].some(path => /\$\{PLUGIN_(ROOT|DATA)\}/.test(path))) {
    throw new Error('A local path contains an Agent Plugins placeholder')
  }
  const root = fileURLToPath(new URL('../../', import.meta.url))
  const { version } = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8'))
  const target = resolve(directory)
  const write = (name, fields) => {
    const $schema = `https://agent-plugins.org/schemas/1.0.0/${name}.schema.json`
    writeFileSync(join(target, name + '.json'), JSON.stringify({ $schema, ...fields }, null, 2) + '\n')
  }
  mkdirSync(target, { mode: 0o700 })
  try {
    // Only ship the skill's own files, even when running from a developer's checkout.
    const skill = 'skills/esp-gsp-ui'
    const references = ['application-integration', 'design-reconstruction', 'lvgl-migration', 'preview', 'project-context']
    const files = ['LICENSE', skill + '/SKILL.md', skill + '/agents/openai.yaml',
      ...references.map(name => `${skill}/references/${name}.md`)]
    for (const file of files) {
      const source = join(root, file)
      if (!lstatSync(source).isFile()) throw new Error(`Expected a regular file: ${source}`)
      const output = join(target, file)
      mkdirSync(dirname(output), { recursive: true })
      copyFileSync(source, output)
    }
    // The portable schema requires a bare command or a plugin-relative executable.
    write('mcp', { mcpServers: { esp_gsp: { type: 'stdio', command: 'node', args, env } } })
    write('plugin', { name: 'esp-gsp', version, description: 'Build and preview ESP-GSP scenes with the project toolchain.' })
  } catch (error) {
    rmSync(target, { recursive: true, force: true })
    throw error
  }
  return target
}

try {
  const { values } = parseArgs({ options: {
    workspace: { type: 'string' }, gspc: { type: 'string' }, sim: { type: 'string' },
    prompts: { type: 'boolean' }, format: { type: 'string' }, 'plugin-dir': { type: 'string' }, help: { type: 'boolean', short: 'h' },
  } })
  if (values.help) console.log(usage)
  else if (values['plugin-dir'] !== undefined) {
    if (values.format !== undefined) throw new Error('Choose either --plugin-dir or --format')
    console.log(localPlugin(values['plugin-dir'], config(values)))
  } else {
    const output = config(values)
    console.log(typeof output === 'string' ? output : JSON.stringify(output, null, 2))
  }
} catch (error) {
  console.error(`${error.message}\n${usage}`)
  process.exitCode = 1
}
