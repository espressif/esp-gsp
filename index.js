// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
//
// SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

import { defineTool } from '@deepseek-ai/dsh-tools'
import { errorDetails, GspError, resolveProject } from './project.js'
import { checkGuide, projectContext, query, verify, verifyInteraction } from './scene-tools.js'
import { executor } from './toolchain.js'

export const name = 'esp-gsp'
export const inject = ['tools', 'workingDirectory', 'shell']

const projectArgs = {
  project: { type: 'string', description: 'Application directory. Default: discover from the current Harness session.' },
  build_dir: { type: 'string', description: 'ESP-IDF build directory if the project uses a custom build path.' },
}
const bundleArg = { type: 'string', description: 'Bundle context path reported by gsp_project_context when several are registered.' }

export function apply(ctx) {
  ctx.inject?.(['skills'], scope => {
    scope.skills.register({
      ...checkGuide,
      source: 'runtime',
      invocation: { modelInvocable: false, userInvocable: true },
    })
  })

  const register = (name, description, parameters, timeoutMs, handler) => {
    const inputs = { ...projectArgs, ...parameters }
    ctx.tools.register(defineTool({
      name,
      description,
      parameters: inputs,
      timeoutMs,
      output: {
        schema: { type: 'json' },
        render: (_args, value) => [{ type: 'text', text: JSON.stringify(value) }],
      },
      async execute(args, exec) {
        try {
          if (!exec.agent) throw new GspError('session_required', 'Open a Harness workspace before using ESP-GSP tools.')
          // A misspelled selector must never fall through to a different preview.
          if (name === 'gsp_verify_interaction') {
            const unknown = Object.keys(args).filter(key => !Object.hasOwn(inputs, key))
            if (unknown.length) {
              throw new GspError('interaction_parameters', 'Remove unsupported interaction parameters.', { unknown })
            }
          }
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
    'Find a GSP Studio project or source export, ESP-IDF application, selected GSPC, target, scenes and Bundle contexts.',
    {}, 300_000, projectContext)
  register('gsp_query',
    'Before creating or editing a GSP scene, use guide mode for version-matched syntax and parent_name examples. For effect templates, request guide mode with charging_orb, effect, glass, carousel or flip_card. Check for recipe.scene and recipe.assets on each card. ' +
    'Use widget mode for field lookup, object mode for a named scene property, or api mode for generated C APIs.',
    {
      mode: { type: 'string', enum: ['widget', 'guide', 'object', 'api'], description: 'Defaults to widget, or guide when recipe_budget_bytes is supplied.' },
      recipe_budget_bytes: { type: 'integer', description: 'Guide only. Compare standalone 240x240 recipe bundle bytes with this limit. Missing reference_fits means unknown. Verify the final project separately.' },
      query: { type: 'string', description: 'Up to eight widget names separated by spaces or commas (widget or guide), a keyword (widget), a named scene object or a C API name.' },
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
  register('gsp_verify_interaction',
    'Preview a PNG of the first frame or verify a tap callback. A lone scene or Studio source export compiles privately. Omit unused fields. For compiled files pass {"mode":"preview","artifact":"sample.gspb","api":"sample.api.json"}.',
    {
      mode: { type: 'string', enum: ['tap', 'preview'], description: 'Defaults to tap, which requires object and callback. Omit both for preview. Read visual.screenshot_path for the PNG.' },
      artifact: { type: 'string', description: 'Workspace path to a .gspb file. Pair with api and omit bundle.' },
      api: { type: 'string', description: 'Matching .api.json path. Requires artifact.' },
      bundle: { type: 'string', description: 'Select a registered context from gsp_project_context. For .gspb files use artifact and api instead.' },
      object: { type: 'string', description: 'Stable authored object name in the initial scene.' },
      callback: { type: 'string', description: 'Expected callback name after the verified tap.' },
      reference_png: { type: 'string', description: 'Only for comparison against an approved PNG in the workspace.' },
      budget_flash_bytes: { type: 'integer', description: 'Only if requested. Positive Bundle size limit in bytes.' },
      allow_changes: {
        type: 'array', description: 'Only with reference_png. Up to 32 allowed regions. Every other pixel must match.',
        items: {
          type: 'object', additionalProperties: false,
          properties: {
            x: { type: 'integer', required: true }, y: { type: 'integer', required: true },
            w: { type: 'integer', required: true }, h: { type: 'integer', required: true },
          },
        },
      },
    }, 95_000, (args, project, run) => verifyInteraction(args, project, run, project.root))

}
