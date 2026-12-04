// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { createHash } from 'node:crypto'
import { stat } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { dirname, join, relative, resolve } from 'node:path'
import { GspError, optional, readText } from './project.js'

const win = process.platform === 'win32'
const pythonOnPath = win ? 'python' : 'python3'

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
  const value = project.cache.gspc_in_tools_dir
  const cached = value && !value.endsWith('-NOTFOUND') ? value : null
  const onPath = project.cache.gspc_on_path
  if (!toolsDir) return onPath && !onPath.endsWith('-NOTFOUND') ? null : cached

  const dir = resolve(project.root, toolsDir)
  const locations = [dir, join(dir, 'bin')]
  if (cached && locations.some(location => relative(location, dirname(cached)) === '')) return cached
  for (const location of locations) {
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
  let expected
  const override = cache.GSPC_EXECUTABLE || process.env.GSPC_EXECUTABLE
  if (override) {
    argv = [projectCommand(root, override)]
    source = cache.GSPC_EXECUTABLE ? 'cmake-cache' : 'environment'
  } else {
    const pin = await readText(join(root, '.gspc_version'))
      ?? (component ? await readText(join(component, '.gspc_version')) : null)
    const sourceManifest = component ? join(component, 'tools', 'gspc', 'Cargo.toml') : null
    if (pin !== null) {
      expected = pin.trim()
      if (!/^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]+)?$/.test(expected)) {
        throw new GspError('invalid_compiler_pin', 'Use an exact GSPC version in .gspc_version.', { pin: expected })
      }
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
      throw new GspError('compiler_unresolved', 'Configure the ESP-IDF project so its selected component supplies a GSPC version.', {
        project: root,
      })
    }
  }

  const invoke = args => run([...argv, ...args], root, { env })
  const probe = await invoke(['compatibility'])
  let compatibility
  try {
    compatibility = compilerResult(probe, 'compatibility', false)
  } catch (error) {
    if (!(error instanceof GspError)) throw error
    throw new GspError('compiler_unavailable',
      source === 'esp-gsp-tools'
        ? 'Install esp-gsp-tools in the project Python environment to resolve the pinned GSPC.'
        : 'The project-selected GSPC could not be started.',
      { ...error.details, source, expected_version: expected ?? null })
  }
  const version = compatibility?.gspc_version
  if (typeof version !== 'string' || (expected && version !== expected)) {
    throw new GspError('compiler_version_mismatch', 'The selected GSPC did not report the expected version.', {
      source, expected_version: expected ?? null, actual_version: version ?? null,
    })
  }
  return {
    info: { source, version, build_commit: compatibility.build_commit ?? null },
    async json(args, { allowFailure = false } = {}) {
      const result = await invoke(args)
      return { code: result.code, value: compilerResult(result, args[0], allowFailure) }
    },
    invoke,
  }
}

export async function buildFirmware(project, run) {
  const idfPath = process.env.IDF_PATH
  const idf = idfPath
    ? [await projectPython(project), join(idfPath, 'tools', 'idf.py')]
    : ['idf.py']
  return run([...idf, '-C', project.root, '-B', project.build.dir, 'build'], project.root, { timeoutMs: 540_000 })
}
