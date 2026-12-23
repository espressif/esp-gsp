// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { createHash } from 'node:crypto'
import { createReadStream } from 'node:fs'
import { readFile, realpath, stat } from 'node:fs/promises'
import path from 'node:path'
import { artifactPath, GspError, inside, optional, readText } from './project.js'
import { readFirmwareBudget, resolveCompiler } from './toolchain.js'

export function samePath(left, right, paths = path) {
  return paths.relative(left, right) === ''
}

async function canonical(file) {
  return await optional(realpath, file) ?? path.resolve(file)
}

function stale(reason, file) {
  return { status: 'stale', reason, file }
}

function ninjaInputs(output, rule, directory) {
  const lines = output.split(/\r?\n/)
  const start = lines.indexOf('  input: ' + rule)
  if (start < 0) return []
  const end = lines.indexOf('  outputs:', start)
  if (end < 0) return []
  return lines.slice(start + 1, end).flatMap(line => {
    const input = /^    (?:\|\|? )?(.+)$/.exec(line)?.[1]
    return input ? [path.resolve(directory, input)] : []
  })
}

export async function observeConfiguration(project, run, bundle) {
  if (project.studio) return { inputs: [] }
  const { root, build, component, cache } = project
  const known = new Set([
    path.join(root, 'CMakeLists.txt'),
    path.join(root, 'main', 'CMakeLists.txt'),
    path.join(root, '.gspc_version'),
    build.description?.config_file,
    component && path.join(component, '.gspc_version'),
  ].filter(file => typeof file === 'string' && path.isAbsolute(file)))
  const graph = path.join(build.dir, 'build.ninja')
  const generated = await optional(stat, graph)
  const ninja = cache?.CMAKE_MAKE_PROGRAM
  if (generated?.isFile() && cache?.CMAKE_GENERATOR === 'Ninja' && ninja && run) {
    try {
      // The native graph includes files loaded by include() and dependencies
      // of subdirectories. Querying it leaves configure and build untouched.
      const query = [ninja, '-t', 'query', 'build.ninja']
      const context = bundle ? await optional(stat, bundle.path) : null
      if (context && generated.mtimeMs > context.mtimeMs) {
        query.push(path.relative(build.dir, bundle.path).split(path.sep).join('/'))
      }
      const result = await run(query, build.dir, { timeoutMs: 5000 })
      // Ninja can return the configure inputs even if it has no edge for the
      // context output, for example with an older or custom generator.
      if (!result.stdout?.truncated) {
        const inputs = new Set(ninjaInputs(result.stdout?.text ?? '', 'RERUN_CMAKE', build.dir))
        if (!inputs.size) return { inputs: [...known], known }
        const bundleInputs = ninjaInputs(result.stdout.text, 'CUSTOM_COMMAND', build.dir)
        return {
          inputs: [...new Set([...known, ...inputs])], known, cmakeInputs: inputs,
          bundleInputs, graph, generated: generated.mtimeMs,
        }
      }
    } catch (error) {
      if (!(error instanceof GspError) || !['sandbox_denied', 'command_timed_out'].includes(error.code)) throw error
    }
  }
  return { inputs: [...known], known }
}

export async function bundleFreshness(project, bundle, observed) {
  const config = observed ?? await observeConfiguration(project)
  const contextPath = bundle.path
  const before = await optional(stat, contextPath)
  if (!before?.isFile()) return stale('The Bundle context is missing.', contextPath)
  if (config.graph && (await optional(stat, config.graph))?.mtimeMs !== config.generated) {
    return stale('CMake regenerated the build graph during this operation.', config.graph)
  }
  const latest = config.generated ?? before.mtimeMs
  const states = await Promise.all(config.inputs.map(input => optional(stat, input)))
  const scenes = await Promise.all((bundle.scenes ?? []).map(canonical))
  // Ninja can list SDK metadata directories among its configuration inputs.
  for (const [i, input] of config.inputs.entries()) {
    const state = states[i]
    // Reconfiguring CMake updates the graph before rebuilding the Bundle.
    // Compare project settings to the snapshot and generated inputs to the graph.
    const projectInput = inside(project.root, input) && !inside(project.build.dir, input)
    const known = config.known.has(input)
    const cmake = /(?:CMakeLists\.txt|\.cmake)$/i.test(input)
    const recorded = known || projectInput ? before.mtimeMs : latest
    const changed = (state?.isFile() && state.mtimeMs > recorded) ||
      (!state && config.cmakeInputs?.has(input) && cmake)
    if (!changed) continue
    // CMake also tracks authored scenes. Their current contents are compiler
    // inputs, while the recorded Bundle still supplies the build settings.
    const source = await canonical(input)
    if (!known && !cmake && scenes.some(scene => samePath(source, scene))) continue
    return stale('A project configuration input changed after the recorded build.', input)
  }

  if (config.bundleInputs?.length) {
    const inputs = await Promise.all(config.bundleInputs.map(canonical))
    const removed = bundle.scenes?.find(scene => !inputs.some(input => samePath(input, scene)))
    if (removed) return stale('A recorded scene is absent from the active Bundle build rule.', removed)
  }
  const context = await optional(readFile, contextPath)
  if (context === null) return stale('The Bundle context is missing.', contextPath)
  return {
    status: 'untracked',
    context_sha256: createHash('sha256').update(context).digest('hex'),
    reason: config.generated > before.mtimeMs
      ? 'CMake generated a newer build graph than this Bundle snapshot.'
      : 'This result uses the recorded Bundle configuration.',
  }
}

function requireFreshness(freshness, bundle) {
  if (freshness.status === 'stale') {
    throw new GspError('stale_bundle_context', 'Build the selected GSP Bundle again before using its context.', {
      bundle: bundle.path, freshness,
    })
  }
}

async function registersScene(bundle, scene) {
  for (const registered of bundle.scenes ?? []) {
    if (samePath(await canonical(registered), scene)) return true
  }
  return false
}

export function sceneCheck(project, scene) {
  return { name: 'gsp_verify', arguments: { project: project.root, scene } }
}

export async function selectBundle(project, report, { requested, scene, run } = {}) {
  if (project.studio && !project.studio.context) {
    const [scene] = project.studio.scenes
    throw new GspError('studio_scene_required', 'Pass one scene path or open a Studio source export for a complete Bundle check.', {
      scenes: project.studio.scenes,
      ...(scene && { next_call: sceneCheck(project, scene) }),
    })
  }
  const contexts = report.contexts ?? []
  let candidates = contexts
  if (requested) {
    const wanted = await canonical(path.resolve(project.root, requested))
    candidates = []
    for (const entry of contexts) {
      if (entry.path && samePath(await canonical(entry.path), wanted)) candidates.push(entry)
    }
  } else if (scene) {
    candidates = []
    for (const entry of contexts) {
      if (await registersScene(entry, scene)) candidates.push(entry)
    }
    if (candidates.length === 0) return null
  }

  const contract = report.build_contract
  if (contract.status !== 'observed') {
    throw new GspError('build_context_required', 'Use the ESP-IDF build directory for this application and build its GSP Bundle first.', {
      build_status: contract.status, reason: contract.message ?? contract.stale_reasons ?? null,
    })
  }
  if (candidates.length > 1) {
    throw new GspError('bundle_selection_required', 'Choose one Bundle context for this operation.', { contexts: candidates })
  }
  const bundle = candidates[0]
  if (bundle?.status !== 'observed') {
    const message = !project.studio && bundle?.error_code === 'compiler_mismatch'
      ? 'Set build_dir to the intended ESP-IDF build. Otherwise use its matching GSPC or rebuild the Bundle with the selected compiler.'
      : 'Select and build a GSP Bundle to obtain a usable context.'
    throw new GspError('bundle_unavailable', message, { contexts })
  }
  const observed = await observeConfiguration(project, run, bundle)
  const freshness = await bundleFreshness(project, bundle, observed)
  requireFreshness(freshness, bundle)
  if (requested && scene && !(await registersScene(bundle, scene))) {
    throw new GspError('scene_not_in_bundle',
      'This scene is not registered in the selected Bundle. Check gsp_project_context for the matching scene and Bundle paths.', {
        scene, bundle: bundle.path,
        next_call: { name: 'gsp_project_context', arguments: {
          project: project.root, ...(project.build.dir && { build_dir: project.build.dir }),
        } },
      })
  }
  return { bundle, freshness, observed }
}

export async function confirmBundle(project, selected) {
  const now = await bundleFreshness(project, selected.bundle, selected.observed)
  requireFreshness(now, selected.bundle)
  if (now.context_sha256 !== selected.freshness.context_sha256) {
    throw new GspError('bundle_context_changed', 'The selected Bundle changed during this operation. Retry with the current context.', {
      bundle: selected.bundle.path,
    })
  }
}

export async function inspectProjectBundles(project, compiler) {
  if (project.studio) {
    const { context, scenes, deployable } = project.studio
    return {
      build_contract: context ? { status: 'observed' } : {
        status: 'unavailable', message: 'Use gsp_verify with one scene or export the source from Studio for full Bundle checks.',
      },
      contexts: context ? [{ path: context, status: 'observed', scenes, deployable }] : [],
      scenes,
    }
  }
  if (project.build.status === 'stale' || project.build.status === 'invalid') {
    return { build_contract: { status: project.build.status, message: project.build.message }, contexts: [], scenes: [] }
  }
  return (await compiler.json(['doctor', project.root, '--build', project.build.dir])).value
}

export function bundleConfiguration(selected) {
  return selected
    ? { kind: 'bundle', path: selected.bundle.path, freshness: selected.freshness }
    : { kind: 'standalone' }
}

async function requireBuiltScenes(selection, contextTime) {
  const scenes = selection.bundle.scenes ?? []
  const states = await Promise.all(scenes.map(scene => optional(stat, scene)))
  const changed = scenes.find((_, index) =>
    !states[index]?.isFile() || states[index].mtimeMs > contextTime)
  if (changed) {
    throw new GspError('stale_bundle_artifacts', 'Rebuild the selected Bundle after changing a registered scene.', {
      bundle: selection.bundle.path, scene: changed,
    })
  }
}

async function checkArtifactDependencies(project, inputs, run) {
  const ninja = project.cache?.CMAKE_MAKE_PROGRAM
  const graph = await optional(stat, path.join(inputs.buildDirectory, 'build.ninja'))
  if (project.cache?.CMAKE_GENERATOR !== 'Ninja' || !ninja || !graph?.isFile()) {
    return { status: 'scene_only', reason: 'ninja_graph_unavailable' }
  }
  const target = path.relative(inputs.buildDirectory, inputs.context).split(path.sep).join('/')
  let result
  try {
    result = await run([ninja, '-n', '-d', 'explain', '--', target], inputs.buildDirectory, {
      env: { NINJA_STATUS: '[%f/%t] ' }, timeoutMs: 5000,
    })
  } catch (error) {
    if (!(error instanceof GspError) || error.code !== 'sandbox_denied') throw error
    return { status: 'scene_only', reason: 'sandbox_denied' }
  }
  const output = result.stdout?.text ?? ''
  const log = (result.stderr || output).trim().slice(-3000)
  if (result.code === 0 && !result.stdout?.truncated && /^ninja: no work to do\.$/m.test(output.trim())) {
    return { status: 'ninja_clean' }
  }
  const rebuild = result.code === 0 && /^\[\d+\/\d+\] /m.test(output)
  if (rebuild || /missing and no known rule to make it/.test(log)) {
    throw new GspError('stale_bundle_artifacts', 'Rebuild the selected Bundle after changing its build inputs.', {
      bundle: inputs.context, log,
    })
  }
  throw new GspError('bundle_dependency_check_failed', 'Ninja could not check the selected Bundle for pending rebuilds.', {
    bundle: inputs.context, log,
  })
}

export async function resolveInteractionArtifacts(project, run, { artifact, api, bundle, mode, budget_flash_bytes }, { buildStudio = false } = {}) {
  const delivery = project.studio?.precompiled
  const deliveredBundle = 'output/bundle.gspb'
  if (delivery && artifact === undefined && api === undefined) {
    artifact = deliveredBundle
    api = 'output/bundle.api.json'
  }
  if (artifact !== undefined || api !== undefined) {
    if (![artifact, api].every(file => typeof file === 'string' && file.trim()) || bundle !== undefined) {
      throw new GspError('interaction_artifact_selection', 'Provide both artifact and api, or select a registered Bundle.')
    }
    const [binary, sidecar] = await Promise.all([
      artifactPath(project, artifact, '.gspb'),
      artifactPath(project, api, '.api.json'),
    ])
    // Spelling out Studio's default pair must still check the delivery manifest.
    if (delivery && samePath(binary, await canonical(path.join(project.root, deliveredBundle)))) {
      return { artifact: binary, api: sidecar, expected_sha256: delivery }
    }
    return { artifact: binary, api: sidecar }
  }

  if (buildStudio && project.studio && !project.studio.context) {
    throw new GspError('studio_export_required',
      'Open a Studio source export, or compile a deployable Bundle in Studio first. ' +
      'Pass the latest successful bundlePath from .gsp-editor/last-compile.json as artifact ' +
      'and the matching *_gsp.api.json beside it as api. Recompile after edits.')
  }
  if (project.build.status !== 'present' && !(buildStudio && project.studio?.context)) {
    if (project.kind === 'scenes' && project.build.status === 'missing' && bundle !== undefined) {
      throw new GspError('build_context_required',
        'bundle selects a build context. To check a scene, pass scene to gsp_verify. ' +
        'Omit bundle to preview or tap the only scene. For compiled files, pass artifact and api.')
    }
    throw new GspError('build_context_required', 'Build the GSP application or provide its build_dir.')
  }
  const compiler = await resolveCompiler(project, run)
  const selection = await selectBundle(project, await inspectProjectBundles(project, compiler), {
    requested: bundle, run,
  })
  if (project.studio) {
    if (!selection.bundle.deployable && (mode !== 'preview' || budget_flash_bytes !== undefined)) {
      throw new GspError('deployable_bundle_required',
        'Update the firmware gsp_add_bundle call with DEPLOYABLE, rebuild, refresh the Studio context and export again. ' +
        'For a screenshot only, use preview mode without a size limit. Check the original size with gsp_verify.')
    }
    return { selection, studio: { context: selection.bundle.path, compiler: compiler.argv } }
  }
  const directory = await realpath(project.build.dir)
  const context = await realpath(selection.bundle.path)
  if (!inside(directory, context)) {
    throw new GspError('invalid_registered_artifacts', 'The registered context must be inside its build directory.')
  }
  const [data, state] = await Promise.all([readFile(context), stat(context)])
  if (createHash('sha256').update(data).digest('hex') !== selection.freshness.context_sha256) {
    throw new GspError('bundle_context_changed', 'The selected Bundle context changed. Retry with the current build.')
  }
  const snapshot = JSON.parse(data.toString('utf8'))
  if (snapshot?.deployable !== true) {
    throw new GspError('deployable_bundle_required', 'Build the selected Bundle with DEPLOYABLE for WASM interaction verification.')
  }
  const { bundle: binary, api_json: sidecar } = snapshot.artifacts ?? {}
  const buildScope = { root: directory, workspace: directory }
  if (![binary, sidecar].every(file => typeof file === 'string' && path.isAbsolute(file))) {
    throw new GspError('invalid_registered_artifacts', 'Rebuild to generate the registered Bundle and API sidecar.')
  }
  await requireBuiltScenes(selection, state.mtimeMs)
  let files
  try {
    files = await Promise.all([
      artifactPath(buildScope, binary, '.gspb'),
      artifactPath(buildScope, sidecar, '.api.json'),
    ])
  } catch (error) {
    if (!(error instanceof GspError)) throw error
    throw new GspError('invalid_registered_artifacts', 'Rebuild to generate both artifacts inside the selected build directory.', {
      bundle: context, ...error.details,
    })
  }
  const [artifactFile, apiFile] = files
  const inputs = {
    artifact: artifactFile, api: apiFile, selection, context, contextTime: state.mtimeMs, buildDirectory: directory,
  }
  await checkArtifactDependencies(project, inputs, run)
  return inputs
}

export async function interactionReport(project, inputs, report, run) {
  if (!inputs.selection) return report
  await confirmBundle(project, inputs.selection)
  if (inputs.studio) return {
    ...report, configuration: bundleConfiguration(inputs.selection),
    ...(report.status !== 'error' && { artifact_freshness: { status: 'compiled' } }),
  }
  await requireBuiltScenes(inputs.selection, inputs.contextTime)
  const freshness = await checkArtifactDependencies(project, inputs, run)
  return {
    ...report,
    configuration: bundleConfiguration(inputs.selection),
    artifacts: { bundle: inputs.artifact, api_json: inputs.api },
    artifact_freshness: freshness,
  }
}

export function verificationReport({ code, value }, scope, compiler, selected) {
  const report = Array.isArray(value) ? { diagnostics: value } : value
  const diagnostics = report.diagnostics ?? []
  const errors = diagnostics.filter(item => item.severity === 'error')
  return {
    status: code !== 0 || errors.length > 0 ? 'failed' : 'ok',
    scope,
    configuration: bundleConfiguration(selected),
    compiler: compiler.info,
    exit_code: code,
    report: {
      ...report,
      diagnostic_count: diagnostics.length,
      diagnostics: [...errors, ...diagnostics.filter(item => item.severity !== 'error')].slice(0, 40),
    },
  }
}

async function readRuntimeBudget(project, bundle, report) {
  if (!report?.identity || !Array.isArray(report.per_scene) || !bundle.path.endsWith('.context.json')) {
    return
  }
  const file = bundle.path.replace(/\.context\.json$/, '.runtime-budget.json')
  const resolved = await optional(realpath, file)
  if (!resolved || !inside(project.build.dir, resolved)) return
  const info = await optional(stat, resolved)
  if (!info?.isFile() || info.size > 16 * 1024) return
  const source = await readText(resolved)
  if (source === null) return

  let budget
  try {
    budget = JSON.parse(source)
  } catch {
    return
  }
  if (budget?.schema_version !== 1 || !['content_id', 'crc32', 'bytes'].every(key =>
    Number.isSafeInteger(report.identity[key]) && budget.identity?.[key] === report.identity[key])) return

  const cache = budget.rgb565_background_cache
  const positiveSize = value => Number.isSafeInteger(value) && value > 0
  const validMode = mode => positiveSize(mode?.snapshot_psram_bytes) &&
    typeof mode.list_viewport_overlaps === 'boolean'
  if (cache?.target !== 'esp32p4' || cache.requires_psram !== true || !positiveSize(cache.mask_psram_bytes) ||
      !Array.isArray(cache.scenes) || cache.scenes.length !== report.per_scene.length ||
      !cache.scenes.every((scene, i) => scene?.scene_id === report.per_scene[i].scene_id &&
        validMode(scene.whole_band) && validMode(scene.lower_partition))) return
  return cache
}

async function readRenderingBudget(project, report) {
  const target = project.build.description?.target
  if (!['esp32c3', 'esp32p4'].includes(target) ||
      report?.profile?.pixel_format !== 'rgb565' || !Array.isArray(report.per_scene)) return
  const file = await optional(realpath, path.join(project.build.dir, 'config', 'sdkconfig.json'))
  const dir = await optional(realpath, project.build.dir)
  if (!file || !dir || !inside(dir, file)) return
  const info = await optional(stat, file)
  if (!info?.isFile() || info.size > 1024 * 1024) return
  const source = await readText(file)
  if (source === null) return
  let sdkconfig
  try {
    sdkconfig = JSON.parse(source)
  } catch {
    return
  }
  if (sdkconfig?.IDF_TARGET !== target || sdkconfig.ESP_GSP_PREBUILT_COMPONENT === true) return
  if (target === 'esp32p4') return p4StripBudget(report.per_scene, sdkconfig)
  if (sdkconfig.ESP_GSP_C3_BOUNDED_BAKED_QOI !== true) return
  const scenes = report.per_scene.flatMap(scene =>
    Number.isSafeInteger(scene.scene_id) && scene.scene_id >= 0 &&
    Number.isSafeInteger(scene.largest_baked_qoi_raw_bytes) && scene.largest_baked_qoi_raw_bytes > 0
      ? [{ scene_id: scene.scene_id, largest_raw_tile_bytes: scene.largest_baked_qoi_raw_bytes }]
      : [])
  if (!scenes.length) return

  const checkpoints = sdkconfig.ESP_GSP_C3_BAKED_QOI_CHECKPOINTS === true
  const slots = sdkconfig.ESP_GSP_C3_BAKED_QOI_CHECKPOINT_SLOTS ?? 8
  if (checkpoints && (!Number.isInteger(slots) || slots < 2 || slots > 8)) return
  return { c3_baked_qoi: {
    target: 'esp32c3',
    evidence: 'generated_sdkconfig',
    scenes: scenes.map(scene => ({
      ...scene,
      full_tile_decode_buffer_bytes: 0,
      lazy_checkpoint_payload_bytes: checkpoints ? slots * 300 : 0,
    })),
  } }
}

function p4StripBudget(pages, config) {
  const kib = config.ESP_GSP_TINT_CACHE_KIB ?? 0
  if (!Number.isInteger(kib) || kib < 0 || kib > 4096) return
  const borrow = config.ESP_GSP_BORROW_IMAGE_STRIPS === true &&
    config.ESP_GSP_ENABLE_IMAGE_CACHE === true && config.ESP_GSP_ENABLE_JPEG === true
  const scenes = []
  for (const { scene_id, jpeg_strip_candidate: strip, tint_cache_candidate: tint } of pages) {
    if (strip?.target !== 'esp32p4' || !Number.isSafeInteger(scene_id) || scene_id < 0) continue
    const scene = { scene_id, resource_id: strip.resource_id }
    if (strip.tint_panel && tint?.target === 'esp32p4' && tint.resource_id === strip.resource_id) {
      const { bytes_per_row_with_tag: stride, source_rows: height } = tint
      if (!Number.isSafeInteger(stride) || stride <= 0 || !Number.isSafeInteger(height) || height <= 0) continue
      scene.tint_rows = borrow ? Math.min(height, Math.floor(kib * 1024 / stride)) : 0
      scene.tint_payload_bytes = scene.tint_rows * stride
    }
    scenes.push(scene)
  }
  if (!scenes.length) return
  return { p4_jpeg_strips: {
    target: 'esp32p4', evidence: 'generated_sdkconfig',
    borrow_configured: borrow, tint_budget_kib: borrow ? kib : 0, scenes,
    note: 'One lazy allocation per image cache. Scene estimates are alternatives. Check Presenter support and actual reuse on device.',
  } }
}

// A measurement is optional and never changes the compiler's verdict.
// Keep it separate from the estimated budget, even when both match.
export async function readTintProfile(project, bundle, report, strips, firmware) {
  if (!strips?.borrow_configured || !strips.tint_budget_kib ||
      !report?.identity || !bundle.path.endsWith('.context.json')) return
  const invalid = { status: 'invalid' }
  const stale = { status: 'mismatch' }
  try {
    const file = await optional(realpath, bundle.path.replace(/\.context\.json$/, '.tint-profile.json'))
    if (!file) return
    if (!inside(await realpath(project.build.dir), file)) return invalid
    const info = await stat(file)
    if (!info.isFile() || info.size > 256 * 1024) return invalid
    const data = JSON.parse(await readFile(file, 'utf8'))
    if (data?.schema_version !== 1 || !Array.isArray(data.samples) ||
        !data.samples.length || data.samples.length > 64 ||
        !/^[a-f0-9]{64}$/.test(data.firmware_sha256)) return invalid
    if (data.target !== strips.target || data.tint_budget_kib !== strips.tint_budget_kib ||
        !['content_id', 'crc32', 'bytes'].every(key => Number.isSafeInteger(report.identity[key]) &&
          data.identity?.[key] === report.identity[key])) return stale
    if (!firmware) return { status: 'firmware_unavailable' }
    const hash = createHash('sha256')
    for await (const chunk of createReadStream(firmware.image_path)) hash.update(chunk)
    const sha = hash.digest('hex')
    if (sha !== data.firmware_sha256) return stale
    const measurements = []
    const count = n => Number.isSafeInteger(n) && n >= 0
    for (const sample of data.samples) {
      if (!sample || typeof sample !== 'object') return invalid
      const { scene_id, workload, frames, elapsed_us, gaps_us, first_submit_us, requested, reused, conflicts,
        releases, peak_payload_bytes } = sample
      const scene = strips.scenes.find(item => item.scene_id === scene_id)
      if (!scene?.tint_rows || peak_payload_bytes > scene.tint_payload_bytes) return stale
      if (typeof workload !== 'string' || !/^[a-zA-Z0-9_-]{1,64}$/.test(workload) ||
          ![frames, elapsed_us, requested, reused, conflicts, releases, peak_payload_bytes].every(count) ||
          !elapsed_us || frames < 2 || reused + conflicts > requested ||
          !Array.isArray(gaps_us) || !gaps_us.length || gaps_us.length >= frames ||
          !gaps_us.every(n => count(n) && n > 0) ||
          (first_submit_us !== undefined && (!Array.isArray(first_submit_us) ||
            first_submit_us.length !== frames - gaps_us.length ||
            !first_submit_us.every(n => count(n) && n > 0))) ||
          gaps_us.reduce((sum, n) => sum + n, 0) +
            (first_submit_us?.reduce((sum, n) => sum + n, 0) ?? 0) > elapsed_us) return invalid
      gaps_us.sort((a, b) => a - b)
      const percentile = p => gaps_us[Math.ceil(gaps_us.length * p / 100) - 1]
      measurements.push({
        scene_id, workload, frames, intervals: gaps_us.length,
        submissions_per_second: Number((frames * 1e6 / elapsed_us).toFixed(3)),
        p95_us: percentile(95), p99_us: percentile(99),
        ...(first_submit_us && { first_submit_us }),
        requested, reused, conflicts, releases, peak_payload_bytes,
        reuse_pct: requested ? Number((100 * reused / requested).toFixed(2)) : null,
        reuse: !requested ? 'unobserved' : reused < requested / 4 ? 'low' : 'observed',
      })
    }
    return { status: 'matched', evidence: 'reported_device_samples', firmware_sha256: sha, measurements }
  } catch (error) {
    if (error instanceof SyntaxError || error.code) return invalid
    throw error
  }
}

export async function verifyProjectBundle(project, compiler, run, requested, budget) {
  const selected = await selectBundle(project, await inspectProjectBundles(project, compiler), { requested, run })
  const command = ['verify', '--context', selected.bundle.path]
  if (budget !== undefined) command.push('--budget-flash', String(budget))
  const result = await compiler.json(command, { allowFailure: true })
  const [cache, rendering, firmware] = await Promise.all([
    readRuntimeBudget(project, selected.bundle, result.value),
    readRenderingBudget(project, result.value),
    readFirmwareBudget(project, run),
  ])
  const profile = await readTintProfile(project, selected.bundle, result.value,
    rendering?.p4_jpeg_strips, firmware)
  await confirmBundle(project, selected)
  const verification = verificationReport(result, 'bundle', compiler, selected)
  if (profile) verification.report.tint_profile = profile
  if (firmware) verification.report.firmware_budget = firmware
  if (cache || rendering) {
    verification.report.runtime_budget = {
      ...verification.report.runtime_budget,
      ...(cache && { rgb565_background_cache: cache }),
      ...rendering,
    }
  }
  return verification
}
