// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { readFile, readdir, realpath, stat } from 'node:fs/promises'
import { basename, dirname, isAbsolute, join, relative, resolve, sep } from 'node:path'

export class GspError extends Error {
  constructor(code, message, details = {}) {
    super(message)
    this.code = code
    this.details = details
  }
}

export function errorDetails(error) {
  return { code: error.code, message: error.message, ...error.details }
}

export async function optional(read, path) {
  try {
    return await read(path)
  } catch (error) {
    if (error.code !== 'ENOENT' && error.code !== 'ENOTDIR') throw error
    return null
  }
}

export function readText(path) {
  return optional(file => readFile(file, 'utf8'), path)
}

export function inside(parent, path) {
  const fromParent = relative(parent, path)
  return !isAbsolute(fromParent) && fromParent !== '..' && !fromParent.startsWith('..' + sep)
}

async function workspacePath(workspace, path) {
  const actual = await optional(realpath, path)
  if (!actual || !inside(workspace, actual)) {
    throw new GspError('workspace_path', 'Select an existing path inside the current workspace.', { path })
  }
  return actual
}

export async function scenePath(project, path) {
  const actual = await workspacePath(project.workspace, resolve(project.root, path))
  if (!(await stat(actual)).isFile()) {
    throw new GspError('invalid_scene', 'Select a scene file.', { path })
  }
  return actual
}

export async function artifactPath(project, path, suffix) {
  const actual = await workspacePath(project.workspace, resolve(project.root, path))
  if (!actual.endsWith(suffix) || !(await stat(actual)).isFile()) {
    throw new GspError('invalid_artifact', `Select an existing ${suffix} file.`, { path })
  }
  return actual
}

async function isGspComponent(root) {
  const marker = await optional(stat, join(root, 'cmake', 'gsp_toolchain.cmake'))
  return marker?.isFile() ?? false
}

async function projectKind(root) {
  const cmake = (await readText(join(root, 'CMakeLists.txt'))) ?? ''
  // Ignore disabled examples and mentions of an SDK path in other commands.
  const commands = cmake.replace(/#\[(=*)\[[\s\S]*?\]\1\]/g, '')
  const includes = commands.matchAll(/^[ \t]*include\s*\(\s*(?:"([^"\r\n]+)"|([^\s)#"]+))/gim)
  if (/^[ \t]*idf_build_process\s*\(/im.test(commands) ||
      Array.from(includes).some(([, quoted, path]) => /(?:^|[/\\])tools[/\\]cmake[/\\]project\.cmake$/i.test(quoted ?? path))) {
    return 'esp-idf'
  }
  if (await isGspComponent(root)) return 'gsp-component'
  if ((await optional(stat, join(root, '.gsp-editor', 'project.json')))?.isFile()) return 'studio'
  if ((await optional(stat, join(root, 'delivery.json')))?.isFile() &&
      ((await optional(stat, join(root, 'build-context.json')))?.isFile() ||
       (await optional(stat, join(root, 'firmware-context.json')))?.isFile())) return 'studio'
  if ((await optional(stat, join(root, 'scenes')))?.isDirectory() &&
      (await optional(stat, join(root, '.gspc_version')))?.isFile()) return 'scenes'
  return null
}

// Bound monorepo discovery and leave generated trees and symlinks out of the walk.
async function nestedProjects(root) {
  const queue = [{ root, depth: 0 }]
  const projects = []
  for (let index = 0; index < queue.length && index < 256; index++) {
    const candidate = queue[index]
    if (candidate.depth > 0) {
      const kind = await projectKind(candidate.root)
      if (kind) {
        projects.push({ root: candidate.root, kind })
        continue
      }
    }
    if (candidate.depth === 3) continue
    const entries = (await optional(readdirWithTypes, candidate.root)) ?? []
    // A custom CMake build may contain copied projects. Keep the selected root and in-source builds.
    if (candidate.depth &&
        entries.some(entry => entry.name === 'CMakeCache.txt' && entry.isFile()) &&
        entries.some(entry => entry.name === 'CMakeFiles' && entry.isDirectory()) &&
        !entries.some(entry => entry.name === 'CMakeLists.txt' && entry.isFile())) {
      continue
    }
    for (const entry of entries) {
      if (queue.length === 256) break
      if (entry.isDirectory() && !/^(?:\.|build(?:$|[-_])|managed_components$|node_modules$|target$)/.test(entry.name)) {
        queue.push({ root: join(candidate.root, entry.name), depth: candidate.depth + 1 })
      }
    }
  }
  return projects
}

function readdirWithTypes(path) {
  return readdir(path, { withFileTypes: true })
}

const projectNotFoundMessage =
  'Open or select an ESP-IDF application, Studio project or export, or ESP-GSP checkout. ' +
  'For standalone scenes, put your GSPC version in .gspc_version next to scenes/ (for example, 0.14.0).'

async function chooseProject(workspace, cwd, requested) {
  if (requested) {
    const root = await workspacePath(workspace, resolve(cwd, requested))
    const kind = await projectKind(root)
    if (kind) return { root, kind }
    throw new GspError('project_not_found', projectNotFoundMessage, { root })
  }
  for (let root = cwd; inside(workspace, root); root = dirname(root)) {
    const kind = await projectKind(root)
    // Studio also saves metadata in ui/. Prefer the enclosing delivery or application when in scope.
    if (kind === 'studio' && basename(root) === 'ui' && root !== workspace) {
      const parent = dirname(root)
      const owner = await projectKind(parent)
      if (owner === 'esp-idf' || (owner === 'studio' && (await optional(stat, join(parent, 'build-context.json')))?.isFile())) {
        return { root: parent, kind: owner }
      }
    }
    if (kind) return { root, kind }
    if (root === workspace) break
  }
  const candidates = await nestedProjects(cwd)
  if (candidates.length === 1) return candidates[0]
  if (candidates.length > 1) {
    throw new GspError('project_selection_required', 'Specify the project path for this call.', { candidates })
  }
  throw new GspError('project_not_found', projectNotFoundMessage, { cwd })
}

async function studioMetadata(root, path) {
  const file = await workspacePath(root, path)
  let value
  try {
    value = JSON.parse(await readText(file))
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error
    throw new GspError('invalid_studio_metadata', 'Repair the invalid JSON or export the source again.', { path })
  }
  if (value?.schema_version !== 1) {
    throw new GspError('invalid_studio_metadata', 'Open and save the project in Studio or export the source again.', { path })
  }
  return value
}

async function studioScenes(root, scenes) {
  if (!Array.isArray(scenes) || scenes.some(path => typeof path !== 'string' || !path.trim())) {
    throw new GspError('invalid_studio_metadata', 'Save a valid scene order in Studio.')
  }
  return Promise.all(scenes.map(path => scenePath({ root, workspace: root }, path)))
}

// Source deliveries are relocatable. Only the compiler's temporary copy uses absolute paths.
export async function readStudioContext(path) {
  const root = dirname(path)
  const spec = await studioMetadata(root, path)
  if (spec.deployable !== undefined && typeof spec.deployable !== 'boolean') {
    throw new GspError('invalid_studio_metadata', 'Expected a boolean deployable flag in build-context.json.', { path })
  }
  spec.scenes = await studioScenes(root, spec.scenes)
  if (!spec.scenes.length || spec.components_dir != null) {
    throw new GspError('invalid_studio_metadata', 'Export the Studio source with its scenes and embedded components.', { path })
  }
  if (spec.localization) {
    const catalog = spec.localization.catalog
    if (typeof catalog !== 'string' || !catalog) {
      throw new GspError('invalid_studio_metadata', 'Select the localization catalog in Studio.', { path })
    }
    spec.localization.catalog = await workspacePath(root, resolve(root, catalog))
  }
  return spec
}

async function describeStudio(root) {
  const file = join(root, 'build-context.json')
  const spec = (await optional(stat, file))?.isFile() ? await readStudioContext(file) : null
  const editor = join(root, '.gsp-editor', 'project.json')
  const metadata = (await optional(stat, editor))?.isFile() ? await studioMetadata(root, editor) : {}
  const manifest = join(root, 'delivery.json')
  if ((await optional(stat, manifest))?.isFile()) {
    const delivery = await studioMetadata(root, manifest)
    if (!spec && delivery.kind === 'precompiled' && delivery.deployable === true && /^[a-f0-9]{64}$/.test(delivery.bundleHash)) {
      return { precompiled: delivery.bundleHash, scenes: [], deployable: true }
    }
    if (!spec || delivery.kind !== 'source') {
      throw new GspError('invalid_studio_metadata', 'Open a complete source or precompiled Studio export.')
    }
  }
  const compiler = spec?.compiler?.gspc_version ?? metadata.toolchain?.gspc
  const preview = metadata.preview ?? {}
  const components = preview.components_dir
  return {
    context: spec ? file : null,
    scenes: spec?.scenes ?? await studioScenes(root, preview.scene_paths ?? metadata.scene_order ?? []),
    compiler: typeof compiler === 'string' ? compiler : null,
    deployable: spec?.deployable === true,
    components: !spec && typeof components === 'string' && components
      ? await workspacePath(root, resolve(root, components)) : null,
    pixel_format: spec?.profile?.pixel_format ?? preview.pixel_format,
  }
}

async function describeBuild(root, requested) {
  const dir = resolve(root, requested || 'build')
  const path = join(dir, 'project_description.json')
  const text = await readText(path)
  if (text !== null) {
    let description
    try {
      description = JSON.parse(text)
    } catch {
      return { dir, path, status: 'invalid', message: 'Invalid project_description.json. Reconfigure the project.' }
    }
    const owner = typeof description?.project_path === 'string' && isAbsolute(description.project_path)
      ? await optional(realpath, description.project_path) : null
    const recordedDir = typeof description?.build_dir === 'string' && isAbsolute(description.build_dir)
      ? await optional(realpath, description.build_dir) : null
    if (owner !== root || recordedDir !== await realpath(dir)) {
      return { dir, path, status: 'stale', message: 'This build directory does not describe the selected project.' }
    }
    return { dir, path, status: 'present', description }
  }
  return { dir, path, status: 'missing' }
}

async function buildCache(root, build) {
  if (build.status === 'invalid' || build.status === 'stale') return {}
  const cache = (await readText(join(build.dir, 'CMakeCache.txt'))) ?? ''
  const values = Object.fromEntries(
    Array.from(cache.matchAll(/^(CMAKE_HOME_DIRECTORY|CMAKE_GENERATOR|CMAKE_MAKE_PROGRAM|GSPC_EXECUTABLE|GSP_TOOLS_DIR|gspc_in_tools_dir|gspc_on_path|PYTHON):[^=\r\n]+=(.*)$/gm),
      ([, key, value]) => [key, value.trim()]),
  )
  const owner = values.CMAKE_HOME_DIRECTORY && await optional(realpath, values.CMAKE_HOME_DIRECTORY)
  if (values.CMAKE_HOME_DIRECTORY && (!owner || relative(root, owner) !== '')) {
    build.status = 'stale'
    build.message = 'CMakeCache.txt belongs to a different project.'
    return {}
  }
  // An external build directory is common. Only reuse cached commands when
  // ESP-IDF or CMake identifies this project as the owner.
  if (build.status !== 'present' && !values.CMAKE_HOME_DIRECTORY) return {}
  return values
}

async function findComponent(project) {
  const { root, kind, build } = project
  if (kind === 'gsp-component') return root
  const paths = build.status === 'present' ? build.description.build_component_paths : undefined
  if (Array.isArray(paths)) {
    const selected = new Set()
    for (const path of paths) {
      if (typeof path === 'string' && isAbsolute(path) && await isGspComponent(path)) {
        selected.add(await realpath(path))
      }
    }
    if (selected.size === 1) return [...selected][0]
    if (selected.size > 1) {
      throw new GspError('component_selection_required', 'The selected build reports multiple GSP components.', {
        candidates: [...selected],
      })
    }
    // A configured build owns component selection.
    return null
  }

  const installed = new Set()
  for (const path of ['components/esp-gsp', 'components/espressif__esp-gsp', 'managed_components/espressif__esp-gsp']) {
    const candidate = join(root, path)
    if (await isGspComponent(candidate)) installed.add(await realpath(candidate))
  }
  if (installed.size === 1) return [...installed][0]
  if (installed.size > 1) {
    throw new GspError('component_selection_required', 'Configure the project to resolve its GSP component.', {
      candidates: [...installed],
    })
  }
  // Source examples can select the enclosing checkout with EXTRA_COMPONENT_DIRS.
  for (let path = dirname(root); path !== dirname(path); path = dirname(path)) {
    if (await isGspComponent(path)) return path
  }
  return null
}

export async function resolveProject(cwd, sessionRoot, args) {
  const workspace = await realpath(sessionRoot)
  const current = await workspacePath(workspace, resolve(cwd))
  const project = await chooseProject(workspace, current, args.project)
  if (project.kind === 'studio') {
    const studio = await describeStudio(project.root)
    return { ...project, workspace, studio, build: { status: 'not_applicable', dir: null }, cache: {}, component: null }
  }
  const build = await describeBuild(project.root, args.build_dir)
  const cache = await buildCache(project.root, build)
  const component = await findComponent({ ...project, build })
  return { ...project, workspace, build, cache, component }
}
