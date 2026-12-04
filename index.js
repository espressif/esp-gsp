// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { defineTool } from '@deepseek-ai/dsh-tools'
import { bundleFreshness, confirmBundle, observeConfiguration, selectBundle } from './bundle-context.js'
import { GspError, resolveProject, scenePath } from './project.js'
import { buildFirmware, executor, resolveCompiler } from './toolchain.js'

export const name = 'esp-gsp'
export const inject = ['tools', 'workingDirectory', 'shell']

const projectArgs = {
  project: { type: 'string', description: 'Application directory. Default: discover from the current Harness session.' },
  build_dir: { type: 'string', description: 'ESP-IDF build directory if the project uses a custom build path.' },
}
const bundleArg = { type: 'string', description: 'Bundle context path reported by gsp_project_context when several are registered.' }

function errorDetails(error) {
  return { code: error.code, message: error.message, ...error.details }
}

function projectInfo(project) {
  return {
    path: project.root,
    kind: project.kind,
    component: project.component,
    build_dir: project.build.dir,
    build_status: project.build.status,
    target: project.build.status === 'present' ? project.build.description.target ?? null : null,
  }
}

async function doctor(project, compiler) {
  if (project.build.status === 'stale' || project.build.status === 'invalid') {
    return { build_contract: { status: project.build.status, message: project.build.message }, contexts: [], scenes: [] }
  }
  return (await compiler.json(['doctor', project.root, '--build', project.build.dir])).value
}

function configuration(selected) {
  return selected
    ? { kind: 'bundle', path: selected.bundle.path, freshness: selected.freshness }
    : { kind: 'standalone' }
}

async function projectContext(_args, project, run) {
  const info = projectInfo(project)
  let compiler
  try {
    compiler = await resolveCompiler(project, run)
  } catch (error) {
    if (!(error instanceof GspError)) throw error
    return { status: 'partial', project: info, compiler: { status: 'unavailable', ...errorDetails(error) } }
  }
  const report = await doctor(project, compiler)
  const entries = report.contexts ?? []
  const observed = entries.some(entry => entry.status === 'observed') ? await observeConfiguration(project, run) : null
  const contexts = await Promise.all(entries.map(async entry => {
    return entry.status === 'observed' ? { ...entry, freshness: await bundleFreshness(project, entry, observed) } : entry
  }))
  return {
    status: 'ok',
    project: info,
    compiler: compiler.info,
    scenes: report.scenes ?? [],
    build_contract: {
      status: report.build_contract.status,
      target: report.build_contract.target?.idf_target ?? null,
      sdkconfig: report.build_contract.sdkconfig?.values ?? null,
      selected_components: report.build_contract.component?.selected_names ?? [],
      details: report.build_contract.stale_reasons?.length
        ? report.build_contract.stale_reasons
        : report.build_contract.message ?? report.build_contract.error ?? report.build_contract.missing ?? null,
    },
    bundle_contexts: contexts,
  }
}

async function queryWidgets(args, compiler) {
  const query = (args.query ?? '').trim()
  if (/^[\w-]+$/.test(query)) {
    try {
      const result = await compiler.json(['cards', '--brief', '--resolve-aliases', '--', query])
      return result.value
    } catch (error) {
      if (!(error instanceof GspError && error.code === 'compiler_command_failed' &&
          error.details.log.includes('unknown widget'))) throw error
    }
  }
  const result = (await compiler.json(['cards', '--list'])).value
  if (!query) return result
  const needle = query.toLowerCase()
  return {
    ...result,
    widgets: result.widgets.filter(widget => (widget.type + ' ' + widget.summary).toLowerCase().includes(needle)),
  }
}

async function projectBundle(project, compiler, run, requested, scene) {
  if (!requested && scene && project.build.status !== 'present') return null
  return selectBundle(project, await doctor(project, compiler), { requested, scene, run })
}

async function query(args, project, run) {
  const mode = args.mode ?? 'widget'
  if (mode !== 'widget' && !args.query?.trim()) {
    throw new GspError('query_required', 'Provide the named object or API in query.')
  }
  const compiler = await resolveCompiler(project, run)
  if (mode === 'widget') {
    return { status: 'ok', compiler: compiler.info, result: await queryWidgets(args, compiler) }
  }

  const scene = args.scene ? await scenePath(project, args.scene) : null
  if (mode === 'object' && (!scene || !args.property?.trim())) {
    throw new GspError('scene_and_property_required', 'Provide scene and property for the named object.')
  }
  const selected = await projectBundle(project, compiler, run, args.bundle, scene)
  if (mode === 'api') {
    const input = scene ? [scene] : []
    if (selected) input.push('--context', selected.bundle.path)
    const result = await compiler.json(['api', '--name=' + args.query, ...input])
    if (selected) await confirmBundle(project, selected)
    return {
      status: 'ok', compiler: compiler.info, scope: scene ? 'scene' : 'bundle',
      configuration: configuration(selected), result: result.value,
    }
  }
  const property = args.runtime_property ? '--runtime-property=' : '--property='
  const command = ['authoring', scene, '--object=' + args.query, property + args.property]
  if (selected) command.push('--context', selected.bundle.path)
  const result = await compiler.json(command)
  if (selected) await confirmBundle(project, selected)
  return { status: 'ok', compiler: compiler.info, configuration: configuration(selected), result: result.value }
}

async function verify(args, project, run) {
  const scope = args.scope ?? (args.scene ? 'scene' : 'bundle')
  const budget = args.budget_flash_bytes
  if (budget !== undefined && (!Number.isSafeInteger(budget) || budget < 1)) {
    throw new GspError('invalid_flash_budget', 'The Bundle flash budget must be a positive integer in bytes.')
  }
  if (scope === 'firmware') {
    if (args.scene || args.bundle || budget !== undefined) {
      throw new GspError('firmware_scope', 'Select the application and build directory for firmware verification. Use a separate Bundle check for a size budget.')
    }
    if (project.kind !== 'esp-idf' || ['invalid', 'stale'].includes(project.build.status)) {
      throw new GspError('idf_project_required', 'Select an ESP-IDF application and its own build directory.')
    }
    const output = await buildFirmware(project, run)
    return {
      status: output.code === 0 ? 'ok' : 'failed',
      scope,
      project: project.root,
      build_dir: project.build.dir,
      exit_code: output.code,
      log_tail: [output.stdout.text.slice(-6000), output.stderr.slice(-3000)].filter(Boolean).join('\n'),
    }
  }
  if (scope === 'scene' && (!args.scene || budget !== undefined)) {
    throw new GspError('scene_required', 'Provide scene for a scene check. Flash budgets require Bundle verification.')
  }
  if (scope === 'bundle' && args.scene) {
    throw new GspError('bundle_scope', 'Bundle verification checks all registered scenes. Use bundle to select its context.')
  }
  const compiler = await resolveCompiler(project, run)
  let selected
  let command
  if (scope === 'scene') {
    const scene = await scenePath(project, args.scene)
    selected = await projectBundle(project, compiler, run, args.bundle, scene)
    command = ['diagnose', '--format', 'json', '--layout-check', scene]
    if (selected) command.push('--context', selected.bundle.path)
  } else {
    selected = await projectBundle(project, compiler, run, args.bundle)
    command = ['verify', '--context', selected.bundle.path]
    if (budget !== undefined) command.push('--budget-flash', String(budget))
  }
  const { code, value } = await compiler.json(command, { allowFailure: true })
  if (selected) await confirmBundle(project, selected)
  const report = Array.isArray(value) ? { diagnostics: value } : value
  const diagnostics = report.diagnostics ?? []
  const failed = code !== 0 || diagnostics.some(item => item.severity === 'error')
  return {
    status: failed ? 'failed' : 'ok',
    scope,
    configuration: configuration(selected),
    compiler: compiler.info,
    exit_code: code,
    report: { ...report, diagnostic_count: diagnostics.length, diagnostics: diagnostics.slice(0, 40) },
  }
}

export function apply(ctx) {
  const register = (name, description, parameters, timeoutMs, handler) => {
    ctx.tools.register(defineTool({
      name,
      description,
      parameters: { ...projectArgs, ...parameters },
      timeoutMs,
      output: {
        schema: { type: 'json' },
        render: (_args, value) => [{ type: 'text', text: JSON.stringify(value) }],
      },
      async execute(args, exec) {
        try {
          if (!exec.agent) throw new GspError('session_required', 'Open a Harness workspace before using ESP-GSP tools.')
          const cwd = await ctx.workingDirectory.ensure(exec.agent, exec.signal)
          const project = await resolveProject(cwd, exec.agent.session.header.cwd ?? cwd, args)
          return await handler(args, project, executor(ctx, exec))
        } catch (error) {
          if (!(error instanceof GspError)) throw error
          return { status: 'error', ...errorDetails(error) }
        }
      },
    }))
  }

  register('gsp_project_context',
    'Identify the ESP-GSP application, its selected GSPC, configured ESP-IDF target and registered Bundle contexts from this session.',
    {}, 300_000, projectContext)
  register('gsp_query',
    'Look up supported ESP-GSP widgets using the project compiler, inspect a named scene object property, or query generated C APIs. Use widget mode for fields and example snippets.',
    {
      mode: { type: 'string', enum: ['widget', 'object', 'api'], description: 'Default: widget.' },
      query: { type: 'string', description: 'Widget type, keyword, named scene object or C API name.' },
      scene: { type: 'string', description: 'Path to a scene relative to the selected project.' },
      property: { type: 'string', description: 'Object property to inspect in object mode.' },
      runtime_property: { type: 'boolean', description: 'In object mode, query the C setter for this property.' },
      bundle: bundleArg,
    }, 300_000, query)
  register('gsp_verify',
    'Verify a recorded ESP-GSP Bundle and resource budget, diagnose one scene with its Bundle configuration when available, or build the ESP-IDF firmware.',
    {
      scope: { type: 'string', enum: ['bundle', 'scene', 'firmware'], description: 'Default: bundle, or scene when a scene path is provided.' },
      scene: { type: 'string', description: 'Scene file for a scene-level check.' },
      bundle: bundleArg,
      budget_flash_bytes: { type: 'integer', description: 'Optional positive Bundle size limit in bytes.' },
    }, 600_000, verify)
}
