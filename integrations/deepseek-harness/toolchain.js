// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdtemp, realpath, rm, stat, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { isAbsolute, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { GspError, inside, optional, readStudioContext, readText } from './project.js'

const win = process.platform === 'win32'
const pythonOnPath = win ? 'python' : 'python3'
const studioCompilerHelp = 'Set GSPC_EXECUTABLE to the matching GSPC for this platform, then restart the tool server.'

// Create the compiler context inside the selected shell. The host and sandbox can have different /tmp mounts.
export async function withStudioContext(path, task, { preview = false } = {}) {
  const spec = await readStudioContext(path)
  // Match the Studio canvas without changing the firmware export or its size check.
  const previewOnly = preview && spec.deployable !== true
  if (previewOnly) spec.deployable = true
  const output = await mkdtemp(join(tmpdir(), 'gsp-studio-'))
  try {
    const context = join(output, 'build-context.json')
    spec.artifacts = {
      bundle: join(output, 'bundle.gspb'), api_json: join(output, 'bundle.api.json'),
      api_header: join(output, 'bundle_gsp.h'),
    }
    await writeFile(context, JSON.stringify(spec))
    return await task(context, output, spec.artifacts, previewOnly)
  } finally {
    await rm(output, { recursive: true, force: true })
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [source, program, ...args] = process.argv.slice(2)
  await withStudioContext(source, context => {
    args[args.indexOf('--context') + 1] = context
    const result = spawnSync(program, args, { stdio: 'inherit' })
    if (result.error) throw result.error
    process.exitCode = result.status ?? 1
  })
}

function shellCommand(argv) {
  // The default DSH executor is PowerShell on Windows and Bash elsewhere.
  const quote = value => "'" + value.replaceAll("'", "'\"'\"'") + "'"
  const quotePowerShell = value => "'" + value.replace(/['‘’‚‛]/gu, '$&$&') + "'"
  return (win ? '& ' : '') + argv.map(win ? quotePowerShell : quote).join(' ')
}

export function executor(ctx, exec) {
  const policy = ctx.get('sandboxPolicy')
  if (ctx.shell.sandboxMode !== undefined && !policy) {
    throw new GspError('missing_sandbox_policy', 'The Harness shell is missing its configured sandbox policy.')
  }
  const sandboxPolicy = policy?.resolve({ session: exec.agent.session })
  return async (argv, workdir, { timeoutMs = 240_000, env } = {}) => {
    exec.signal.throwIfAborted()
    const spec = ctx.shell.resolve({
      command: shellCommand(argv),
      workdir,
      signal: exec.signal,
      timeoutMs,
      stdoutMaxBytes: 4 * 1024 * 1024,
      sandboxPolicy,
      env,
    })
    const result = await (await ctx.shell.execute(spec)).result()
    exec.signal.throwIfAborted()
    if (result.timedOut) {
      throw new GspError('command_timed_out', 'The GSP command exceeded its time budget.', { timeout_ms: result.timeoutMs })
    }
    if (result.sandbox?.runnerFailed || result.sandbox?.denied) {
      throw new GspError('sandbox_denied', 'The Harness sandbox could not run the GSP command.', {
        mode: result.sandbox.mode,
        log: result.stderr.text.slice(-2000),
      })
    }
    if (result.exitCode === null) {
      throw new GspError('command_interrupted', 'The GSP command stopped before producing a result.')
    }
    return { code: result.exitCode, stdout: result.stdout, stderr: result.stderr.text }
  }
}

function projectCommand(root, value) {
  return /[/\\]/.test(value) ? resolve(root, value) : value
}

async function offlineCompiler(project, toolsDir) {
  if (!toolsDir) {
    const onPath = project.cache.gspc_on_path
    if (onPath && !onPath.endsWith('-NOTFOUND')) return null
    const cached = project.cache.gspc_in_tools_dir
    return cached && !cached.endsWith('-NOTFOUND') ? cached : null
  }

  const dir = resolve(project.root, toolsDir)
  for (const location of [dir, join(dir, 'bin')]) {
    const executable = join(location, win ? 'gspc.exe' : 'gspc')
    if ((await optional(stat, executable))?.isFile()) return executable
  }
  throw new GspError('offline_compiler_missing', 'Place the pinned GSPC executable in GSP_TOOLS_DIR or its bin subdirectory.', {
    path: dir,
  })
}

async function projectPython(project) {
  const prefix = process.env.IDF_PYTHON_ENV_PATH
  const exported = prefix ? join(prefix, win ? 'Scripts/python.exe' : 'bin/python') : null
  for (const candidate of [project.cache.PYTHON, exported]) {
    if (candidate && (await stat(candidate).catch(() => null))?.isFile()) return candidate
  }
  return pythonOnPath
}

export async function readFirmwareBudget(project, run) {
  const { build } = project
  const idf = build.description?.idf_path
  if (build.status !== 'present' || typeof idf !== 'string' || !isAbsolute(idf)) return
  const root = await optional(realpath, build.dir)
  if (!root) return
  const metadata = await optional(realpath, join(root, 'flasher_args.json'))
  if (!metadata || !inside(root, metadata)) return
  const metadataStat = await optional(stat, metadata)
  if (!metadataStat?.isFile() || metadataStat.size > 65536) return
  let flasher
  try {
    flasher = JSON.parse(await readText(metadata))
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error
    return
  }
  const app = flasher?.app
  const table = flasher?.['partition-table']
  const flashSize = flasher?.flash_settings?.flash_size
  if (![app, table].every(entry => typeof entry?.file === 'string' &&
      /^0x[0-9a-f]+$/i.test(entry.offset ?? '') && flasher.flash_files?.[entry.offset] === entry.file) ||
      typeof flashSize !== 'string' || !/^\d+MB$/.test(flashSize)) return

  const [imageFile, tableFile] = await Promise.all([app, table].map(entry => optional(realpath, resolve(root, entry.file))))
  if (!imageFile || !tableFile || !inside(root, imageFile) || !inside(root, tableFile)) return
  const parser = join(idf, 'components', 'partition_table', 'gen_esp32part.py')
  const [image, partitionTable, parserFile] = await Promise.all([imageFile, tableFile, parser].map(file => optional(stat, file)))
  if (!image?.isFile() || !image.size || !partitionTable?.isFile() || !parserFile?.isFile()) return

  let decoded
  try {
    decoded = await run([await projectPython(project), parser, '--quiet', '--offset', table.offset,
      '--flash-size', flashSize, tableFile], root, { timeoutMs: 5000, env: { PYTHONDONTWRITEBYTECODE: '1' } })
  } catch (error) {
    if (!(error instanceof GspError) ||
        !['sandbox_denied', 'command_unavailable', 'command_timed_out'].includes(error.code)) throw error
    return
  }
  if (decoded.code !== 0 || decoded.stdout.truncated) return
  const appOffset = Number(app.offset)
  const matching = decoded.stdout.text.matchAll(/^([^,\r\n]+),app,([^,\r\n]+),(0x[\da-f]+),(\d+)([KM]?),.*$/gim)
  const partition = [...matching].find(row => Number(row[3]) === appOffset)
  if (!partition) return
  const [, label, subtype, , size, units] = partition
  const limit = Number(size) * (units === 'M' ? 1048576 : units === 'K' ? 1024 : 1)
  if (!Number.isSafeInteger(limit) || limit <= 0) return
  const previous = [image, partitionTable, metadataStat]
  const current = await Promise.all([imageFile, tableFile, metadata].map(file => optional(stat, file)))
  if (!previous.every((file, index) =>
    file.size === current[index]?.size && file.mtimeMs === current[index].mtimeMs)) return
  return {
    evidence: 'idf_flash_artifacts',
    image_path: imageFile,
    image_bytes: image.size,
    partition: { label, subtype, offset_bytes: appOffset, size_bytes: limit },
    remaining_bytes: limit - image.size,
    fits: image.size <= limit,
  }
}

function compilerResult(result, command, allowFailure) {
  if (result.stdout.truncated) {
    throw new GspError('compiler_output_limit', 'The GSPC report exceeded the output limit.', { command })
  }
  if (result.code === 0 || allowFailure) {
    try {
      return JSON.parse(result.stdout.text)
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error
    }
  }
  throw new GspError('compiler_command_failed', 'GSPC did not return a valid report.', {
    command,
    exit_code: result.code,
    log: (result.stderr || result.stdout.text).trim().slice(-4000),
  })
}

export async function resolveCompiler(project, run) {
  const { root, cache, component } = project
  let argv
  let source
  let env
  const override = cache.GSPC_EXECUTABLE || process.env.GSPC_EXECUTABLE
  // CMake may explicitly select a different compiler for firmware. For a
  // standalone scene or Studio project, an executable only selects the path.
  let pin = null
  if (override && project.studio?.context) {
    pin = project.studio.compiler
  } else if (!override || project.kind === 'scenes' || project.kind === 'studio') {
    pin = await readText(join(root, '.gspc_version'))
    if (!override && component) pin ??= await readText(join(component, '.gspc_version'))
    pin ??= project.studio?.compiler ?? null
  }
  const expected = pin?.trim()
  if (expected !== undefined && !/^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]+)?$/.test(expected)) {
    throw new GspError('invalid_compiler_pin', 'Use an exact GSPC version in .gspc_version.', { pin: expected })
  }
  if (override) {
    argv = [projectCommand(root, override)]
    source = cache.GSPC_EXECUTABLE ? 'cmake-cache' : 'environment'
  } else {
    const sourceManifest = component ? join(component, 'tools', 'gspc', 'Cargo.toml') : null
    if (expected) {
      const offline = await offlineCompiler(project, cache.GSP_TOOLS_DIR || process.env.GSP_TOOLS_DIR)
      if (offline) {
        argv = [offline]
        source = 'gsp-tools-dir'
      } else {
        const pathCompiler = cache.gspc_on_path && !cache.gspc_on_path.endsWith('-NOTFOUND')
          ? cache.gspc_on_path : 'gspc'
        const installed = await run([pathCompiler, '--version'], root)
        if (installed.code === 0 && installed.stdout.text.trim() === 'gspc ' + expected) {
          argv = [pathCompiler]
          source = 'matching-path'
        } else {
          argv = [await projectPython(project), '-m', 'gsp.execute', '--version', expected, 'gspc']
          source = 'esp-gsp-tools'
        }
      }
    } else if (sourceManifest && await readText(sourceManifest) !== null) {
      argv = ['cargo', 'run', '--quiet', '--manifest-path', sourceManifest, '--package', 'gsp-cli', '--']
      source = 'source-checkout'
      const cacheKey = createHash('sha256').update(component).digest('hex').slice(0, 12)
      env = { CARGO_TARGET_DIR: process.env.CARGO_TARGET_DIR || join(tmpdir(), 'esp-gsp-dsh', cacheKey) }
    } else {
      const message = project.studio ? studioCompilerHelp
        : 'Set GSPC_EXECUTABLE to the matching GSPC, or configure the ESP-IDF project to select its component.'
      throw new GspError('compiler_unresolved', message, { project: root })
    }
  }

  const invoke = args => {
    const studio = project.studio?.context
    const index = args.indexOf('--context')
    const prefix = studio && index >= 0 && args[index + 1] === studio
      ? [process.execPath, fileURLToPath(import.meta.url), studio] : []
    return run([...prefix, ...argv, ...args], root, { env })
  }
  const probe = await invoke(['compatibility'])
  let compatibility
  try {
    compatibility = compilerResult(probe, 'compatibility', false)
  } catch (error) {
    if (!(error instanceof GspError)) throw error
    let message = 'The project-selected GSPC could not be started.'
    if (project.studio) {
      message = studioCompilerHelp
    } else if (source === 'esp-gsp-tools') {
      message = 'Install esp-gsp-tools in the project Python environment to resolve the pinned GSPC.'
    }
    throw new GspError('compiler_unavailable', message, { ...error.details, source, expected_version: expected ?? null })
  }
  const version = compatibility?.gspc_version
  if (typeof version !== 'string' || (expected && version !== expected)) {
    throw new GspError('compiler_version_mismatch', 'The selected GSPC did not report the expected version.', {
      source, expected_version: expected ?? null, actual_version: version ?? null,
    })
  }
  return {
    argv,
    info: { source, version, build_commit: compatibility.build_commit ?? null },
    async json(args, { allowFailure = false } = {}) {
      const result = await invoke(args)
      const value = compilerResult(result, args[0], allowFailure)
      if (project.studio?.context && value?.context) value.context = project.studio.context
      return { code: result.code, value }
    },
    invoke,
  }
}

export function widgetNames(query) {
  const names = (query ?? '').split(/[\s,，、]+/).filter(Boolean)
  return names.length <= 8 && names.every(name => /^[\w-]+$/.test(name)) ? names : []
}

export async function queryGuide(project, run, query) {
  const widgets = widgetNames(query)
  if (!widgets.length) {
    throw new GspError('guide_widgets_required', 'Provide one to eight widget names, for example container button.')
  }
  const compiler = await resolveCompiler(project, run)
  const { value } = await compiler.json(['cards', '--brief', '--guide', '--resolve-aliases', '--', ...widgets])
  return { status: 'ok', compiler: compiler.info, result: value }
}

export async function resolveSimulator(project) {
  const explicit = process.env.GSP_SIM_EXECUTABLE
  if (explicit) return [projectCommand(project.root, explicit)]
  const toolsDir = project.cache.GSP_TOOLS_DIR || process.env.GSP_TOOLS_DIR
  if (toolsDir) {
    const root = resolve(project.root, toolsDir)
    for (const directory of [root, join(root, 'bin')]) {
      for (const name of ['gsp_sim_host', 'sim']) {
        const executable = join(directory, win ? name + '.exe' : name)
        if ((await optional(stat, executable))?.isFile()) return [executable]
      }
    }
    throw new GspError('simulator_unavailable', 'Place the matching sim or gsp_sim_host in GSP_TOOLS_DIR or set GSP_SIM_EXECUTABLE.')
  }
  const manifest = project.component ? await readText(join(project.component, 'idf_component.yml')) : null
  const version = /^version:[ 	]+["']?(\d+\.\d+\.\d+(?:-[0-9A-Za-z.+-]+)?)["']?[ 	]*$/m.exec(manifest ?? '')?.[1]
  if (!version) {
    throw new GspError('simulator_unavailable', 'Set GSP_SIM_EXECUTABLE to the simulator paired with the project.')
  }
  return [await projectPython(project), '-m', 'gsp.execute', '--version', version, 'sim']
}

export async function buildFirmware(project, run) {
  const idfPath = process.env.IDF_PATH
  const idf = idfPath
    ? [await projectPython(project), join(idfPath, 'tools', 'idf.py')]
    : ['idf.py']
  return run([...idf, '-C', project.root, '-B', project.build.dir, 'build'], project.root, { timeoutMs: 540_000 })
}
