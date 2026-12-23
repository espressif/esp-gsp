// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { fileURLToPath } from 'node:url'
import {
  bundleConfiguration, bundleFreshness, confirmBundle, inspectProjectBundles, interactionReport,
  observeConfiguration, resolveInteractionArtifacts, sceneCheck, selectBundle, verificationReport, verifyProjectBundle,
} from './bundle-context.js'
import { errorDetails, GspError, scenePath } from './project.js'
import { resolveInteractionChecks } from './simulator-check.js'
import { buildFirmware, queryGuide, resolveCompiler, resolveSimulator, widgetNames } from './toolchain.js'

// Only sent when the user selects the guide in Harness or an MCP client.
export const checkGuide = {
  name: 'gsp-check',
  description: 'Check ESP-GSP scenes, preview the first frame or test a named tap.',
  content: `Shortest route, one tool at a time. Read status first. Check suggested fixes before retrying.
Widget examples: skip project context. Call once (space-separated): gsp_query {"query":"<widget names>"}
Read result.widgets[].example.
Known scene path: verify via compiler: gsp_verify {"scene":"<path>.json"}
Read report.diagnostics and suggestions.
Only for unknown scene paths or project version lookup: gsp_project_context {}
Wait. If verifying and exactly one scene is found, execute next_call exactly as returned.
Runtime first frame: gsp_verify_interaction {"mode":"preview","artifact":"<path>.gspb","api":"<path>.api.json"}
Runtime tap: gsp_verify_interaction {"artifact":"<path>.gspb","api":"<path>.api.json","object":"<object>","callback":"<callback>"}
No compiled files: omit both artifact and api. Never invent paths or use empty strings.
Omit comparisons and budgets unless requested. Never assume a zero budget.
Check paths, units, value types and digest prefix length. Report only verified values in requested language, format and length.`,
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

function standaloneProject(project, args) {
  return project.kind === 'scenes' && project.build.status === 'missing' &&
    args.bundle === undefined && args.build_dir === undefined
}

async function loneScene(project, report) {
  if (report.scenes?.length !== 1 || report.contexts?.length) return
  // Doctor can also list stale entries. Never guess a scene or read outside the workspace.
  try {
    return await scenePath(project, report.scenes[0])
  } catch (error) {
    if (!(error instanceof GspError) || !['workspace_path', 'invalid_scene'].includes(error.code)) throw error
  }
}

async function standaloneInput(project, compiler) {
  const report = await inspectProjectBundles(project, compiler)
  const scene = report.build_contract.status === 'unavailable' && await loneScene(project, report)
  if (!scene) {
    throw new GspError('build_context_required',
      'Pass scene to gsp_query or gsp_verify. For a multi-scene preview, pack a deployable Bundle and pass artifact and api.')
  }
  return { scene, compiler: compiler.argv }
}

export async function projectContext(args, project, run) {
  const info = projectInfo(project)
  if (project.studio?.precompiled) {
    return {
      status: 'ok', project: info, compiler: { status: 'not_required' }, scenes: [], bundle_contexts: [],
      delivery: { kind: 'precompiled', expected_bundle_sha256: project.studio.precompiled },
      next_call: { name: 'gsp_verify_interaction', arguments: { project: project.root, mode: 'preview' } },
    }
  }
  let compiler
  try {
    compiler = await resolveCompiler(project, run)
  } catch (error) {
    if (!(error instanceof GspError)) throw error
    return {
      status: 'partial', project: info, compiler: { status: 'unavailable', ...errorDetails(error) },
      ...(project.studio && { scenes: project.studio.scenes, expected_gspc: project.studio.compiler }),
    }
  }
  const report = await inspectProjectBundles(project, compiler)
  const entries = report.contexts ?? []
  const observed = entries.some(entry => entry.status === 'observed') ? await observeConfiguration(project, run) : null
  const contexts = await Promise.all(entries.map(async entry => {
    return entry.status === 'observed' ? { ...entry, freshness: await bundleFreshness(project, entry, observed) } : entry
  }))
  const draft = project.studio && !project.studio.context
  const scene = draft || standaloneProject(project, args) ? await loneScene(project, report) : null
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
    ...(scene && { next_call: sceneCheck(project, scene) }),
  }
}

async function searchWidgets(query, compiler) {
  const result = (await compiler.json(['cards', '--list'])).value
  if (!query) return result
  const needle = query.toLowerCase()
  return {
    ...result,
    widgets: result.widgets.filter(widget => (widget.type + ' ' + widget.summary).toLowerCase().includes(needle)),
  }
}

async function queryWidgets(args, compiler) {
  const query = (args.query ?? '').trim()
  const names = widgetNames(query)
  // Keep the single-name fast path and prefer existing keyword hits for phrases.
  const single = names.length === 1 && names[0] === query
  const matches = single ? null : await searchWidgets(query, compiler)
  if (!names.length || matches?.widgets.length) return matches
  try {
    const result = await compiler.json(['cards', '--brief', '--resolve-aliases', '--', ...names])
    return result.value
  } catch (error) {
    if (!(error instanceof GspError && error.code === 'compiler_command_failed' &&
        error.details.log.includes('unknown widget'))) throw error
    return matches ?? searchWidgets(query, compiler)
  }
}

async function projectBundle(project, compiler, run, requested, scene) {
  if (!requested && scene && project.build.status !== 'present' && !project.studio?.context) return null
  return selectBundle(project, await inspectProjectBundles(project, compiler), { requested, scene, run })
}

function sceneOptions(project, selected) {
  if (selected) return ['--context', selected.bundle.path]
  return project.studio?.components ? ['--components-dir', project.studio.components] : []
}

export async function query(args, project, run) {
  const limit = args.recipe_budget_bytes
  const mode = args.mode ?? (limit === undefined ? 'widget' : 'guide')
  if (limit !== undefined && (mode !== 'guide' || !Number.isSafeInteger(limit) || limit < 1)) {
    throw new GspError('invalid_recipe_budget', 'Use a positive byte limit in guide mode.')
  }
  if (mode === 'guide') {
    const guide = await queryGuide(project, run, args.query)
    if (limit !== undefined) {
      // Older compilers and non-effect widgets have no reference sizes.
      for (const card of guide.result.widgets ?? []) {
        const bytes = card.recipe?.reference_bundle_bytes
        if (!bytes) continue
        card.reference_fits = {
          rgb565: Number.isSafeInteger(bytes.rgb565) ? bytes.rgb565 <= limit : null,
          rgb888: Number.isSafeInteger(bytes.rgb888) ? bytes.rgb888 <= limit : null,
        }
      }
    }
    return guide
  }
  if ((mode === 'object' || mode === 'api') && !args.query?.trim()) {
    throw new GspError('query_required', 'Provide the named object or API in query.')
  }
  const compiler = await resolveCompiler(project, run)
  if (mode === 'widget') {
    return { status: 'ok', compiler: compiler.info, result: await queryWidgets(args, compiler) }
  }

  let scene = args.scene ? await scenePath(project, args.scene) : null
  if (mode === 'api' && args.scene === undefined && standaloneProject(project, args)) {
    scene = (await standaloneInput(project, compiler)).scene
  }
  if (mode === 'object' && (!scene || !args.property?.trim())) {
    throw new GspError('scene_and_property_required', 'Provide scene and property for the named object.')
  }
  const selected = await projectBundle(project, compiler, run, args.bundle, scene)
  if (mode === 'api') {
    const input = scene ? [scene] : []
    input.push(...sceneOptions(project, selected))
    const result = await compiler.json(['api', '--name=' + args.query, ...input])
    if (selected) await confirmBundle(project, selected)
    return {
      status: 'ok', compiler: compiler.info, scope: scene ? 'scene' : 'bundle',
      configuration: bundleConfiguration(selected), result: result.value,
    }
  }
  const property = args.runtime_property ? '--runtime-property=' : '--property='
  const command = ['authoring', scene, '--object=' + args.query, property + args.property]
  command.push(...sceneOptions(project, selected))
  const result = await compiler.json(command)
  if (selected) await confirmBundle(project, selected)
  return { status: 'ok', compiler: compiler.info, configuration: bundleConfiguration(selected), result: result.value }
}

export async function verify(args, project, run) {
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
  if (project.studio?.precompiled) {
    throw new GspError('studio_source_required', 'This delivery has no editable scenes. Use preview mode to check the packaged Bundle.', {
      next_call: {
        name: 'gsp_verify_interaction',
        arguments: { project: project.root, mode: 'preview', ...(budget !== undefined && { budget_flash_bytes: budget }) },
      },
    })
  }
  const compiler = await resolveCompiler(project, run)
  if (scope === 'bundle') {
    if (standaloneProject(project, args)) {
      const { scene } = await standaloneInput(project, compiler)
      const preview = { name: 'gsp_verify_interaction', arguments: {
        project: project.root, mode: 'preview', budget_flash_bytes: budget,
      } }
      throw new GspError('build_context_required',
        'Pass scene for a standalone check. Check a Bundle budget with a standalone preview.', {
          next_call: budget === undefined ? sceneCheck(project, scene) : preview,
        })
    }
    return verifyProjectBundle(project, compiler, run, args.bundle, budget)
  }
  const scene = await scenePath(project, args.scene)
  const selected = await projectBundle(project, compiler, run, args.bundle, scene)
  const command = ['diagnose', '--format', 'json', '--layout-check', scene]
  command.push(...sceneOptions(project, selected))
  if (!selected && ['rgb565', 'rgb888'].includes(project.studio?.pixel_format)) {
    command.push('--pixel-format', project.studio.pixel_format)
  }
  const result = await compiler.json(command, { allowFailure: true })
  if (selected) await confirmBundle(project, selected)
  return verificationReport(result, 'scene', compiler, selected)
}

export async function verifyInteraction(args, project, run, outputRoot) {
  if (args.mode !== undefined && !['tap', 'preview'].includes(args.mode)) {
    throw new GspError('interaction_mode', 'Use preview for a screenshot or tap to check a callback.')
  }
  const { object, callback } = args
  const preview = args.mode === 'preview'
  if (preview && (object !== undefined || callback !== undefined)) {
    throw new GspError('preview_inputs', 'Remove object and callback for a preview, or use tap mode to verify the interaction.')
  }
  if (!preview && ![object, callback].every(value => typeof value === 'string' && value.trim())) {
    throw new GspError('interaction_inputs_required', 'Provide the named object and expected callback.')
  }
  const checks = await resolveInteractionChecks(project, args)
  const inputs = standaloneProject(project, args) && args.artifact === undefined && args.api === undefined
    ? { standalone: await standaloneInput(project, await resolveCompiler(project, run)) }
    : await resolveInteractionArtifacts(project, run, args, { buildStudio: true })
  // The Harness shell can mount a private /tmp. Keep returned PNG paths visible to the client.
  if (preview || checks.visual) checks.visual = { ...checks.visual, output_root: outputRoot }
  const simulator = await resolveSimulator(project)
  const helper = fileURLToPath(new URL('./simulator-check.js', import.meta.url))
  const request = {
    bundle: inputs.artifact, api: inputs.api, studio: inputs.studio, standalone: inputs.standalone,
    object, callback, simulator, preview, expected_sha256: inputs.expected_sha256, ...checks,
  }
  const output = await run([process.execPath, helper, JSON.stringify(request)],
    project.root, { timeoutMs: inputs.studio || inputs.standalone ? 90_000 : 30_000 })
  const log = output.stderr.trim().slice(-3000)
  if (!output.stdout.truncated) {
    try {
      const report = JSON.parse(output.stdout.text)
      return interactionReport(project, inputs, report.status === 'error' && log ? { ...report, log } : report, run)
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error
    }
  }
  throw new GspError('simulator_command_failed', 'The simulator did not return an interaction report.', {
    exit_code: output.code, log,
  })
}
