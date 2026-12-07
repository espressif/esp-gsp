// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { createHash } from 'node:crypto'
import { readFile, realpath, stat } from 'node:fs/promises'
import path from 'node:path'
import { GspError, inside, optional } from './project.js'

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

export async function selectBundle(project, report, { requested, scene, run } = {}) {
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
      for (const registered of entry.scenes ?? []) {
        if (samePath(await canonical(registered), scene)) {
          candidates.push(entry)
          break
        }
      }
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
    throw new GspError('bundle_unavailable', 'Select and build a GSP Bundle to obtain a usable context.', { contexts })
  }
  const observed = await observeConfiguration(project, run, bundle)
  const freshness = await bundleFreshness(project, bundle, observed)
  requireFreshness(freshness, bundle)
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
