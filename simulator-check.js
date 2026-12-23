// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { spawn, spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { createReadStream } from 'node:fs'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { once } from 'node:events'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { artifactPath, GspError } from './project.js'
import { withStudioContext } from './toolchain.js'

const missingBundleHash = 'Rebuild or re-export with a matching GSPC to include the Bundle SHA-256 in the API sidecar.'
const headerLimit = 8192
const messageLimit = 1024 * 1024
const separator = Buffer.from('\r\n\r\n')

async function* messages(stream) {
  let buffer = Buffer.alloc(0)
  let length = null
  for await (const chunk of stream) {
    buffer = Buffer.concat([buffer, chunk])
    for (;;) {
      if (length === null) {
        const split = buffer.indexOf(separator)
        if (split < 0) {
          if (buffer.length > headerLimit) throw new Error('Simulator response header is too large.')
          break
        }
        const header = buffer.subarray(0, split).toString('ascii')
        const size = /^content-length:\s*(\d+)\s*$/im.exec(header)?.[1]
        length = Number(size)
        if (split > headerLimit || !Number.isSafeInteger(length) || length < 1 || length > messageLimit) {
          throw new Error('Invalid simulator response length.')
        }
        buffer = buffer.subarray(split + separator.length)
      }
      if (buffer.length < length) break
      const next = JSON.parse(buffer.subarray(0, length).toString('utf8'))
      buffer = buffer.subarray(length)
      length = null
      yield next
    }
  }
  if (buffer.length || length !== null) throw new Error('Incomplete simulator response.')
}

async function fileIdentity(file) {
  const hash = createHash('sha256')
  let bytes = 0
  for await (const chunk of createReadStream(file)) {
    bytes += chunk.length
    hash.update(chunk)
  }
  return { sha256: hash.digest('hex'), bytes }
}

export async function resolveInteractionChecks(project, { reference_png, allow_changes, budget_flash_bytes }) {
  const checks = { budget_flash_bytes }
  if (budget_flash_bytes !== undefined && (!Number.isSafeInteger(budget_flash_bytes) || budget_flash_bytes < 1)) {
    throw new GspError('invalid_flash_budget', 'The Bundle flash budget must be a positive integer in bytes.')
  }
  if (reference_png === undefined && allow_changes === undefined) return checks
  if (typeof reference_png !== 'string' || !reference_png.trim()) {
    throw new GspError('visual_reference_required',
      'For image comparisons, set reference_png to an existing PNG in the workspace. ' +
      'Omit reference_png and allow_changes when no comparison was requested.')
  }
  const regions = allow_changes === undefined ? [] : allow_changes
  const keys = ['x', 'y', 'w', 'h']
  if (!Array.isArray(regions) || regions.length > 32 || !regions.every(region =>
    region && Object.keys(region).length === keys.length && keys.every(key =>
      Number.isInteger(region[key]) && region[key] >= (key === 'w' || key === 'h' ? 1 : 0) &&
      region[key] <= 0xffff_ffff))) {
    throw new GspError('invalid_visual_regions', 'Use up to 32 rectangles with integer x, y, w and h.')
  }
  return { ...checks, visual: { reference: await artifactPath(project, reference_png, '.png'), allow_changes: regions } }
}

function resourceBudget({ artifact, resource_costs: costs }, binary) {
  if (costs?.per_scene === undefined) {
    return { status: 'unavailable', reason: 'compiler_sidecar_missing_ledger' }
  }
  if (!artifact?.sha256) throw new GspError('resource_ledger_bundle_mismatch', missingBundleHash)
  if (artifact.sha256 !== binary.sha256 || artifact.bytes !== binary.bytes) {
    throw new GspError('resource_ledger_bundle_mismatch', 'The compiler resource ledger belongs to a different Bundle.')
  }
  if (!Array.isArray(costs.per_scene) || !costs.per_scene.length || !costs.storage ||
      !Array.isArray(costs.per_scene_notes)) {
    throw new GspError('invalid_resource_ledger', 'The compiler sidecar has an incomplete resource ledger.')
  }
  return {
    status: 'available', source: 'compiler', bundle_sha256: binary.sha256,
    storage: costs.storage, per_scene: costs.per_scene, notes: costs.per_scene_notes,
  }
}

async function captureScreenshot(call, { output_root, ...visual }, sameFrame) {
  const dir = await mkdtemp(output_root ? join(output_root, '.gsp-visual-') : join(tmpdir(), 'gsp-visual-'))
  const file = join(dir, 'frame.png')
  const diff = join(dir, 'frame.diff.png')
  try {
    const capture = await call('screenshot', { path: file, format: 'png', ...visual })
    const comparison = capture?.comparison
    if (capture?.path !== file || (visual.reference && (comparison?.diff_path !== diff ||
        typeof comparison.matched !== 'boolean' || !/^[a-f0-9]{64}$/.test(comparison.reference?.sha256)))) {
      throw new Error('The simulator did not return a complete screenshot comparison.')
    }
    const frameInfo = sameFrame ? capture.frame_info : null
    if (sameFrame && (!(frameInfo?.seq > 0) || !Array.isArray(frameInfo.damage) ||
        (visual.reference && !Object.hasOwn(comparison, 'first_outside_pixel')))) {
      throw new Error('The simulator did not return same-frame damage and pixel diagnostics.')
    }
    const screenshot = await fileIdentity(file)
    return {
      frameInfo,
      visual: {
        ...comparison, width: capture.width, height: capture.height,
        screenshot_path: file, screenshot_sha256: screenshot.sha256,
        ...(visual.reference && { diff_sha256: (await fileIdentity(diff)).sha256 }),
      },
    }
  } catch (error) {
    await rm(dir, { recursive: true, force: true }).catch(() => {})
    throw error
  }
}

/** Launch one simulator session for an initial-frame preview or a verified tap. */
export async function checkInteraction({ bundle, api, object, callback, simulator, visual, budget_flash_bytes, preview = false, expected_sha256 }) {
  const [binary, sidecar] = await Promise.all([fileIdentity(bundle), readFile(api)])
  if (expected_sha256 && binary.sha256 !== expected_sha256) {
    throw new GspError('studio_delivery_mismatch', 'The Bundle differs from delivery.json. Export the precompiled package again.')
  }
  const apiHash = createHash('sha256').update(sidecar).digest('hex')
  const document = JSON.parse(sidecar)
  const resource_budget = resourceBudget(document, binary)
  const budget = budget_flash_bytes === undefined ? null : {
    limit_bytes: budget_flash_bytes, used_bytes: binary.bytes,
    remaining_bytes: budget_flash_bytes - binary.bytes,
    within_budget: binary.bytes <= budget_flash_bytes,
  }
  const [command, ...prefix] = simulator
  const windows = process.platform === 'win32'
  const child = spawn(command, [
    ...prefix, '--bundle', bundle, '--api-json', api, '--headless', '--fail-on-error',
    '--api-listen', 'stdio', '--input-mode', 'api-exclusive',
  ], { stdio: ['pipe', 'pipe', 'pipe'], detached: !windows, windowsHide: true })
  let reaped = false
  const closed = once(child, 'close')
  // A spawn failure can happen before the first pipe write.
  closed.then(() => { reaped = true }, () => { reaped = true })
  child.stdin.on('error', () => {})
  let log = ''
  child.stderr.setEncoding('utf8').on('data', chunk => { log = (log + chunk).slice(-3000) })
  const responses = messages(child.stdout)
  const callbacks = []
  let observe = false
  let id = 0
  function stop() {
    if (!child.pid || reaped) return
    // A versioned gsp.execute process owns the actual simulator.
    if (windows && prefix.length) {
      spawnSync('taskkill.exe', ['/PID', String(child.pid), '/T', '/F'],
        { stdio: 'ignore', timeout: 2000, windowsHide: true })
    } else if (!windows) {
      try {
        process.kill(-child.pid, 'SIGKILL')
        return
      } catch {}
    }
    child.kill('SIGKILL')
  }
  const watchdog = setTimeout(stop, 15_000)
  try {
    await once(child, 'spawn')
    async function call(method, params) {
      const request = Buffer.from(JSON.stringify({ jsonrpc: '2.0', id: ++id, method, params }))
      if (child.stdin.destroyed) throw new Error('Simulator input is closed.')
      child.stdin.write(`Content-Length: ${request.length}\r\n\r\n`)
      child.stdin.write(request)
      for (;;) {
        const { done, value } = await responses.next()
        if (done) throw new Error(`Simulator exited while waiting for ${method}.`)
        if (value.id === id) {
          if (value.error) throw new Error(`${method}: ${value.error.message}`)
          return value.result
        }
        if (observe && value.method === 'callback' && callbacks.length < 64) {
          callbacks.push(value.params)
        }
      }
    }

    const capabilities = await call('capabilities')
    if (capabilities.named_api !== true) {
      if (!preview) throw new Error('A tap requires a named object and callback. Use preview mode for an unnamed UI.')
      if (!document.artifact?.sha256) throw new Error(missingBundleHash)
      // A valid sidecar can have no named entries. Check the identity loaded by the simulator.
      if (capabilities.named_api !== false || capabilities.resource_memory_version !== 1) {
        throw new Error('Set GSP_SIM_EXECUTABLE to a matching simulator supporting resource_memory v1 for unnamed previews.')
      }
      const loaded = (await call('resource_memory', {}))?.observed_at?.bundle
      if (!loaded?.sha256) {
        throw new Error('Set GSP_SIM_EXECUTABLE to a matching simulator that reports the loaded Bundle SHA-256.')
      }
      if (loaded.sha256 !== binary.sha256 || loaded.bytes !== binary.bytes) {
        throw new Error('The simulator loaded a different Bundle. Use the API sidecar from the same build.')
      }
    }
    if (visual?.reference && capabilities.screenshot_compare_version !== 1) {
      throw new Error('The selected simulator does not support screenshot comparison version 1.')
    }
    if (!preview) {
      const subscribed = await call('subscribe', { events: ['callback'] })
      if (!subscribed.subscribed?.includes('callback')) throw new Error('Simulator callback subscription failed.')
    }
    await call('wait', { frames: 1 })
    const sameFrame = capabilities.screenshot_frame_info_version === 1
    const initial = !visual || !sameFrame ? await call('frame_info') : null
    const capture = visual ? await captureScreenshot(call, visual, sameFrame) : null
    const frameInfo = capture ? capture.frameInfo : initial
    const seq = frameInfo?.seq ?? initial?.seq
    if (!(seq > 0)) throw new Error('The simulator produced no submitted frame.')
    const comparison = capture?.visual
    if (!preview) {
      observe = true
      const tap = await call('tap_object', { name: object, require_verified: true })
      if (tap.ok !== true || tap.target_verified !== true) {
        throw new Error('The simulator could not verify the named tap target.')
      }
      await call('wait', { frames: 3 })
      observe = false
    }
    await call('quit')
    child.stdin.end()
    const [exit] = await closed
    if (exit !== 0) throw new Error(`Simulator exited with status ${exit}.`)
    const [bundleAfter, apiAfter] = await Promise.all([fileIdentity(bundle), fileIdentity(api)])
    if (bundleAfter.sha256 !== binary.sha256 || apiAfter.sha256 !== apiHash) {
      throw new Error('A simulator input changed during validation.')
    }
    const matched = preview || callbacks.some(event => event.callback === callback)
    return {
      status: matched && (comparison?.matched ?? true) && (budget?.within_budget ?? true) ? 'ok' : 'failed',
      bundle_sha256: binary.sha256, api_sha256: apiHash,
      runtime_version: capabilities.runtime_version ?? null,
      ...(preview ? { mode: 'preview' } : { object, expected_callback: callback, callbacks, target_verified: true }),
      frame: seq, frame_info: frameInfo, resource_budget,
      ...(comparison && { visual: comparison }),
      ...(budget && { bundle_budget: budget }),
    }
  } catch (error) {
    stop()
    await closed.catch(() => {})
    if (error.code === 'ENOENT' && error.path === command) {
      throw new GspError('simulator_unavailable', 'Set GSP_SIM_EXECUTABLE to the matching simulator and restart the tool server.')
    }
    error.simulatorLog = log.trim()
    throw error
  } finally {
    clearTimeout(watchdog)
    stop()
    await closed.catch(() => {})
  }
}

async function checkStandalone({ standalone: { scene, compiler }, ...checks }) {
  const output = await mkdtemp(join(tmpdir(), 'gsp-scene-'))
  try {
    const [program, ...args] = compiler
    const bundle = join(output, 'app.gspb')
    const result = spawnSync(program, [...args, 'pack', scene, '--deployable',
      '--gen-dir', output, '--api-header', join(output, 'app_gsp.h'), '-o', bundle], {
      encoding: 'utf8', windowsHide: true, timeout: 60_000,
    })
    if (result.error) throw result.error
    if (result.status !== 0) {
      throw new GspError('scene_compile_failed', 'Check the standalone scene and retry.', {
        next_call: { name: 'gsp_verify', arguments: { project: process.cwd(), scene } },
        log: (result.stderr || result.stdout).trim().slice(-2000),
      })
    }
    const report = await checkInteraction({ ...checks, bundle, api: join(output, 'app_gsp.api.json') })
    return { ...report, configuration: { kind: 'standalone', scene }, artifact_freshness: { status: 'compiled' } }
  } finally {
    await rm(output, { recursive: true, force: true })
  }
}

// Use the selected GSPC, not workspace scripts or an old output/ snapshot.
async function checkStudio({ studio, ...checks }) {
  return withStudioContext(studio.context, async (context, output, artifacts, previewOnly) => {
    const [program, ...args] = studio.compiler
    const request = { id: 1, method: 'compile/build', params: { context, output } }
    const result = spawnSync(program, [...args, 'daemon'], {
      input: JSON.stringify(request) + '\n', encoding: 'utf8', windowsHide: true,
      maxBuffer: 32 * 1024 * 1024, timeout: 60_000,
    })
    if (result.error) throw result.error
    const response = result.stdout.split('\n').filter(Boolean).map(line => JSON.parse(line)).find(item => item.id === 1)
    if (result.status !== 0 || !response?.ok || !response.result?.success) {
      const errors = response?.result?.diagnostics?.filter(item => item.severity === 'error') ?? []
      const message = errors.length
        ? 'Fix the listed errors and retry. Run gsp_verify for full diagnostics if needed.'
        : 'Run gsp_verify on the source export for compiler diagnostics.'
      throw new GspError('studio_compile_failed', message, {
        next_call: { name: 'gsp_verify', arguments: {
          project: dirname(studio.context),
          ...(checks.budget_flash_bytes !== undefined && { budget_flash_bytes: checks.budget_flash_bytes }),
        } },
        ...(errors.length ? { diagnostics: errors.slice(0, 8) } : { log: (result.stderr || result.stdout).trim().slice(-2000) }),
      })
    }
    const report = await checkInteraction({ ...checks, bundle: artifacts.bundle, api: artifacts.api_json })
    if (previewOnly) report.preview_only = true
    return report
  }, { preview: checks.preview && checks.budget_flash_bytes === undefined })
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    const request = JSON.parse(process.argv[2])
    const check = request.studio ? checkStudio : request.standalone ? checkStandalone : checkInteraction
    const report = await check(request)
    process.stdout.write(JSON.stringify(report) + '\n')
    process.exitCode = report.status === 'ok' ? 0 : 1
  } catch (error) {
    const report = { status: 'error', message: error.message }
    if (error instanceof GspError) Object.assign(report, { code: error.code }, error.details)
    if (error.simulatorLog) report.log = error.simulatorLog
    process.stdout.write(JSON.stringify(report) + '\n')
    process.exitCode = 1
  }
}
