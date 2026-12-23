// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { execFile } from 'node:child_process'
import { McpServer } from '@modelcontextprotocol/server'
import { StdioServerTransport } from '@modelcontextprotocol/server/stdio'
import { readFile, realpath, stat } from 'node:fs/promises'
import { parseArgs, promisify } from 'node:util'
import { z } from 'zod'
import { errorDetails, GspError, resolveProject } from '../deepseek-harness/project.js'
import { checkGuide, projectContext, query, verify, verifyInteraction } from '../deepseek-harness/scene-tools.js'

const { values } = parseArgs({ options: { workspace: { type: 'string' }, prompts: { type: 'boolean' } } })
if (!values.workspace) throw new Error('Pass --workspace with the GSP workspace directory.')
const workspace = await realpath(values.workspace)
if (!(await stat(workspace)).isDirectory()) throw new Error('The workspace must be a directory.')

const executeFile = promisify(execFile)

async function runLocal([file, ...args], cwd, { env, signal, timeoutMs = 240_000 } = {}) {
  const maxBuffer = 4 * 1024 * 1024
  try {
    const { stdout, stderr } = await executeFile(file, args, {
      cwd, env: { ...process.env, ...env }, signal, timeout: timeoutMs, maxBuffer,
    })
    return { code: 0, stdout: { text: stdout, truncated: false }, stderr }
  } catch (error) {
    // A missing PATH probe should still allow the pinned esp-gsp-tools fallback.
    if (error.code === 'ENOENT' && args.length === 1 && args[0] === '--version') {
      return { code: 127, stdout: { text: '', truncated: false }, stderr: '' }
    }
    if (error.code === 'ERR_CHILD_PROCESS_STDIO_MAXBUFFER') {
      return { code: 1, stdout: { text: '', truncated: true }, stderr: '' }
    }
    if (error.killed && !signal?.aborted) {
      throw new GspError('command_timed_out', 'The GSP command exceeded its time budget.', { timeout_ms: timeoutMs })
    }
    if (typeof error.code !== 'number') {
      throw new GspError('command_unavailable', 'The project tool could not run to completion.', {
        reason: error.code ?? error.signal,
      })
    }
    return { code: error.code, stdout: { text: error.stdout, truncated: false }, stderr: error.stderr }
  }
}

function toolResponse(report) {
  return {
    content: [{ type: 'text', text: JSON.stringify(report) }],
    structuredContent: report,
    isError: report.status !== 'ok',
  }
}

function toolError(error) {
  const report = { status: 'error', message: error.message }
  if (error.simulatorLog) report.log = error.simulatorLog
  if (error instanceof GspError) Object.assign(report, errorDetails(error))
  return toolResponse(report)
}

const { version } = JSON.parse(await readFile(new URL('./package.json', import.meta.url), 'utf8'))
const server = new McpServer({ name: 'esp-gsp', version })
const textInput = z.string().trim().min(1)
const projectInput = textInput.optional().describe('GSP project directory within the configured workspace.')
const buildInput = textInput.optional().describe('ESP-IDF build directory if the project uses a custom build path.')
const bundleInput = textInput.optional().describe('Registered Bundle context path when the build has several Bundles.')
const sceneInput = textInput.optional().describe('Scene file relative to the selected project.')

function invoke(handler) {
  return async (args, { signal }) => {
    try {
      const context = await resolveProject(workspace, workspace, args)
      const run = (argv, cwd, options) => runLocal(argv, cwd, { ...options, signal })
      return toolResponse(await handler(args, context, run))
    } catch (error) {
      return toolError(error)
    }
  }
}

// Some clients add two model-facing tools whenever a server advertises prompts.
if (values.prompts) {
  server.registerPrompt(checkGuide.name, {
    description: checkGuide.description,
    argsSchema: z.object({ task: z.string().trim().min(1).describe('What to check in the current ESP-GSP project.') }),
  }, ({ task }) => ({
    messages: [{ role: 'user', content: { type: 'text', text: `${checkGuide.content}\n\n${task}` } }],
  }))
}

server.registerTool('gsp_project_context', {
  description: 'Inspect a Studio project, delivery or ESP-IDF application for the selected compiler, target, scene order and Bundle contexts.',
  inputSchema: z.object({ project: projectInput, build_dir: buildInput }),
  annotations: { readOnlyHint: true, destructiveHint: false },
}, invoke(projectContext))

server.registerTool('gsp_query', {
  description: 'Read authoring syntax, look up a widget or named object property, or resolve a generated C API using the project-selected GSPC. For effect templates, request guide mode with charging_orb, effect, glass, carousel or flip_card. Check for recipe.scene and recipe.assets on each card.',
  inputSchema: z.object({
    project: projectInput,
    build_dir: buildInput,
    bundle: bundleInput,
    mode: z.enum(['widget', 'guide', 'object', 'api']).optional().describe('Defaults to widget, or guide when recipe_budget_bytes is supplied.'),
    recipe_budget_bytes: z.number().int().positive().optional().describe('Guide only. Compare standalone 240x240 recipe bundle bytes with this limit. Missing reference_fits means unknown. Verify the final project separately.'),
    query: textInput.describe('Up to eight widget names separated by spaces or commas (widget or guide), a keyword (widget), a named scene object or a C API name.'),
    scene: sceneInput,
    property: textInput.optional().describe('Object property to inspect in object mode.'),
    runtime_property: z.boolean().optional().describe('In object mode, query the generated setter for the property.'),
  }),
  annotations: { readOnlyHint: true, destructiveHint: false },
}, invoke(query))

server.registerTool('gsp_verify', {
  description: 'Diagnose a single GSP scene, or verify the registered Bundle and its per-scene resource ledger against a flash budget.',
  inputSchema: z.object({
    project: projectInput,
    build_dir: buildInput,
    scope: z.enum(['scene', 'bundle']).optional().describe('Defaults to scene when a scene path is provided, or bundle otherwise.'),
    scene: sceneInput,
    bundle: bundleInput,
    budget_flash_bytes: z.number().int().positive().optional().describe('Maximum packed Bundle bytes.'),
  }),
  annotations: { readOnlyHint: true, destructiveHint: false },
}, invoke(verify))

server.registerTool('gsp_verify_interaction', {
  description: 'Preview the first frame or verify a named tap and callback in WASM. Privately compiles a lone standalone scene or a Studio source export. Returns the verified Bundle SHA-256.',
  inputSchema: z.object({
    project: projectInput,
    build_dir: buildInput,
    bundle: bundleInput,
    mode: z.enum(['tap', 'preview']).optional().describe('Default tap requires object and callback. Preview takes neither and returns visual.screenshot_path.'),
    artifact: textInput.optional().describe('Optional explicit .gspb in the workspace. Provide both artifact and api.'),
    api: textInput.optional().describe('API sidecar for an explicit artifact.'),
    object: textInput.optional().describe('Authored name of the tap target.'),
    callback: textInput.optional().describe('Expected named callback.'),
    reference_png: textInput.optional().describe('Approved reference PNG in the workspace.'),
    budget_flash_bytes: z.number().int().positive().optional().describe('Maximum byte size for the same verified Bundle.'),
    allow_changes: z.array(z.object({
      x: z.number().int().nonnegative(), y: z.number().int().nonnegative(),
      w: z.number().int().positive(), h: z.number().int().positive(),
    }).strict()).max(32).optional().describe('Regions that may differ from the reference. All other pixels must match.'),
  }).strict(),
  annotations: { readOnlyHint: false, destructiveHint: false },
}, invoke(verifyInteraction))

await server.connect(new StdioServerTransport())
