# ESP-GSP tools for local MCP clients

This local stdio MCP server reads authoring syntax from the project-selected GSPC and checks scene interactions in WASM. It shares both checks with the DeepSeek Harness integration.

## Connect

Use Node.js 20+ with a local stdio client. Keep `integrations/codex-mcp` and `integrations/deepseek-harness` together. Use the ESP-GSP repository or the extracted MCP source package. Installing dependencies requires network access or a populated npm cache.

Set absolute paths in your shell. `GSP_REPO` contains `integrations/`, `GSP_WORKSPACE` is the project directory the server can access, and `GSPC` and `GSP_SIM` point to the project's matching executables (`gspc` and `sim`, with `.exe` on Windows).

For a standalone project, put the GSPC version your scenes use (for example, `0.14.0`) in `.gspc_version` next to `scenes/`. Set `GSPC` to the matching compiler.

Run these commands on the machine that starts the server. Replace `mcpServers` with the format in the table.
On Windows use absolute paths to `gspc.exe` and `sim.exe`.
For a precompiled Studio export, omit `--gspc "$GSPC"` from the command below. If using `codex mcp add`, omit `--env "GSPC_EXECUTABLE=$GSPC"` instead.

```sh
npm ci --ignore-scripts --prefix "$GSP_REPO/integrations/codex-mcp"
node "$GSP_REPO/integrations/codex-mcp/config.js" --workspace "$GSP_WORKSPACE" --gspc "$GSPC" --sim "$GSP_SIM" --format mcpServers
```

| Client | `--format` | Where to merge the entry |
| --- | --- | --- |
| Claude Code | `mcpServers` | `.mcp.json` |
| Cursor / Cursor Agent CLI | `mcpServers` | `.cursor/mcp.json`. For the CLI, review the command, then run `cursor-agent mcp enable esp_gsp` and `cursor-agent mcp list-tools esp_gsp` |
| [OpenClaw](https://docs.openclaw.ai/cli/mcp/registry) | `openclaw` | Merge `esp_gsp` under `mcp.servers` in `~/.openclaw/openclaw.json`. Run `openclaw mcp probe esp_gsp --json` |
| [MCPorter](https://github.com/openclaw/mcporter/blob/main/docs/config.md) | `mcpServers` | `config/mcporter.json`. Set `"imports": []` at the top level to skip other clients’ entries. Run `mcporter list --json` |
| [TRAE IDE](https://docs.trae.cn/ide_add-mcp-servers) | `mcpServers` | Enable project MCP under **Settings → MCP**, then use `.trae/mcp.json` |
| [TRAE CLI 2.0](https://docs.trae.cn/cli_mcp) | `codex` | `.trae/traecli.toml` in a trusted project |
| [Baidu Comate AI IDE (Zulu)](https://comate.baidu.com/docs/IDE%E5%8A%9F%E8%83%BD/MCP/) | `mcpServers` | Open **More → MCP → + Configure** in Zulu. Merge the server into the project’s `.comate/mcp.json` and review tool requests |
| [ZCode](https://zcode.z.ai/en/docs/mcp-services) | `mcpServers` | **MCP Servers → New → Workspace → JSON**. Paste the full JSON for one server, including `mcpServers`. Review, enable and trust it, then start a new session |
| [Cline](https://docs.cline.bot/mcp/mcp-overview) | `mcpServers` | In the extension, open **MCP Servers → Configure → Configure MCP Servers**. The CLI defaults to `~/.cline/data/settings/cline_mcp_settings.json` |
| [Cherry Studio](https://cherryai.com/docs/en/advanced-basic/extensions/mcp/) | `mcpServers` | In **Settings → MCP → Add**, import the full JSON. Review automatic approvals before assigning tools to an agent |
| Qwen Code | `mcpServers` | Project `.qwen/settings.json`. Check `qwen mcp list`. If approval is pending, review the command, run `qwen mcp approve esp_gsp` and start a new session |
| Gemini CLI | `mcpServers` | `.gemini/settings.json`. Gemini in [Android Studio](https://developer.android.com/studio/gemini/add-mcp-server) does not support local stdio. |
| Kimi Code CLI, WorkBuddy | `mcpServers` | `.kimi-code/mcp.json` or `.workbuddy/mcp.json` |
| [Qoder CLI](https://docs.qoder.com/cli/mcp-reference), [Factory Droid](https://docs.factory.com/harness/mcp) | `mcpServers` | `.qoder/settings.local.json` or `.factory/mcp.json` |
| [Devin CLI](https://docs.devin.ai/cli/extensibility/mcp/configuration) 3000.3+ | `mcpServers` | `.devin/mcp_config.local.json` |
| [Junie CLI](https://junie.jetbrains.com/docs/junie-cli-mcp-configuration.html) | `mcpServers` | `.junie/mcp/mcp.json` in a trusted project |
| [JetBrains AI Assistant](https://www.jetbrains.com/help/ai-assistant/mcp.html) | `mcpServers` | **Settings → Tools → AI Assistant → Model Context Protocol (MCP) → Add → STDIO**. Set **Server level** to the current project. |
| [Antigravity CLI](https://antigravity.google/docs/mcp/?tab=cli) | `mcpServers` | `.agents/mcp_config.json` in the project. For a global entry use `~/.gemini/config/mcp_config.json`. On 1.6.1, `agy mcp list` checks global entries only. |
| [Kiro IDE](https://kiro.dev/docs/mcp/configuration/), [Continue for VS Code](https://docs.continue.dev/customize/deep-dives/mcp) | `mcpServers` | `.kiro/settings/mcp.json` or `.continue/mcpServers/mcp.json` |
| GitHub Copilot CLI, VS Code with Copilot harness | `copilot` | `.mcp.json` in the trusted project root |
| Existing VS Code editor-managed configuration (`servers`) | `vscode-legacy` | `.vscode/mcp.json` |
| OpenCode v1, Kilo CLI | `opencode` | `opencode.json` or `kilo.json` under `mcp` |
| OpenCode v2 | `opencode-v2` | `opencode.jsonc` under `mcp.servers` |
| [Mistral Vibe CLI](https://docs.mistral.ai/vibe/code/cli/mcp-servers) | `vibe` | In a trusted project, add one `[[mcp_servers]]` entry to `.vibe/config.toml`. Review each tool request. |
| Zed | `zed` | `.zed/settings.json` → `context_servers` |
| Codex with manual setup | `codex` | `~/.codex/config.toml` |

To test the local server before signing in, run `npm test --prefix "$GSP_REPO/integrations/codex-mcp"`.
The tests use temporary projects. Then connect from a trusted project and check for four tools.
In OpenCode v2, start a session before relying on `mcp list`.

TRAE IDE requires a `command` without spaces. If the Node.js path contains spaces, make sure the client can
find `node` on its `PATH`, then set `command` to `node`. TRAE CLI accepts the TOML from `codex`. Register each server once.

For Continue, open and save the file in VS Code and check **Tools → MCP Servers → esp_gsp**.
Use Agent mode with a tool-capable model and review each request. In Qoder CLI, trust the project
before using local settings and sign in to test calls.

For a new Copilot setup in VS Code, use the workspace-root `.mcp.json`. In a trusted workspace,
run `MCP: List Servers`. If no Copilot session is active, choose `Show locally configured servers…`
→ `esp_gsp` → `Start Server` and check for four tools. Avoid registering the server in both files.

If you use the [ESP-IDF extension](https://docs.espressif.com/projects/vscode-esp-idf-extension/en/latest/additionalfeatures/language-tools.html),
keep its services and add `esp_gsp` separately. Point `--workspace` to the same application directory. Use ESP-IDF to build and flash.

For [Zed external agents](https://zed.dev/docs/ai/external-agents), register the server in Zed or in the agent. Duplicate names
can select different workspaces in Gemini CLI and Junie CLI. If Junie lists zero tools, ask it to
enable `esp_gsp`, then review each request.

For LM Studio, choose `mcpServers` and open the client's local MCP JSON editor.
For CodeBuddy Code, take the object at `mcpServers.esp_gsp`, add `"type": "stdio"`
and pass it as the final JSON argument to
`cbc mcp add-json -s local esp_gsp`. After signing in, call `gsp_project_context` and check the returned
workspace. A connected server can still require sign-in before the first chat.

The command prints a snippet and leaves settings untouched. Keep host paths private. Merge only the
`esp_gsp` entry, preserving your other servers. Review the command and project directory before granting
trust. Regenerate with the new `--workspace` when switching projects. A copied entry still points to the original directory. Define `esp_gsp` in one place.
For example, Copilot CLI skips project settings in untrusted folders and may still use a global
server pointing to another project. Reconnect from the target project root, call
`gsp_project_context` with `{}` and check `project.path` and the compiler version before testing a scene.
Choose a format supported by your installed version. These are local stdio configuration examples.
A hosted client needs a local process launcher. This server checks files on disk. Use Studio MCP to edit an open scene.

### Load the skill and tools together

Clients that support local [Agent Plugins](https://agent-plugins.org/compatible-clients) can load the
`esp-gsp-ui` skill and four tools together. Choose this **or** the server entry above.
Keep `LICENSE`, `skills/` and `integrations/` together. After `npm ci`, choose a new directory outside your repository.
The client's `PATH` must include Node.js 20+. For precompiled exports, omit `--gspc "$GSPC"`.

```sh
node "$GSP_REPO/integrations/codex-mcp/config.js" --workspace "$GSP_WORKSPACE" --gspc "$GSPC" --sim "$GSP_SIM" --plugin-dir "$HOME/esp-gsp-local"
```

Review `mcp.json`. It contains absolute paths on this machine. Keep the source package in place.
Keep the generated directory private.

- [Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) can load it for one session with `copilot --plugin-dir "$HOME/esp-gsp-local"`.
- In [OpenClaw](https://docs.openclaw.ai/plugins/bundles), run `openclaw plugins install "$HOME/esp-gsp-local"`. Review the prompts. Check `openclaw plugins inspect esp-gsp --json` for `bundleFormat` set to `agent` and `mcpServers` in `bundleCapabilities`.

In that Copilot session or a new OpenClaw session, call the tool ending in `gsp_project_context`
and check the project path. A visible skill alone does not confirm that the tools loaded.

When switching projects or tools, generate into a **new directory** and pass that path to Copilot.
OpenClaw installs a copy. Review the new `mcp.json` and save any edits to the installed `esp-gsp` copy
before replacing it. On OpenClaw 2026.12.16, `openclaw plugins install --force --no-enable "$HOME/esp-gsp-local-b"`
replaces that copy with the new directory's contents and preserves the enabled or disabled state.

### One goose CLI session

After installing the dependencies above, start [goose](https://goose-docs.ai/docs/guides/goose-cli-commands/)
in Bash. Keep the inner quotes for spaces. This example assumes paths without double quotes.

```sh
GSPC_EXECUTABLE="$GSPC" GSP_SIM_EXECUTABLE="$GSP_SIM" \
goose session --with-extension "esp_gsp:node \"$GSP_REPO/integrations/codex-mcp/server.js\" --workspace \"$GSP_WORKSPACE\""
```

### Codex CLI shortcut

Run `codex mcp get esp_gsp` first. Use the shortcut below **only for a new global registration**
after installing the dependencies. Running `add` again can reset disabled tools, timeouts and other settings.

```sh
codex mcp add esp_gsp --env "GSPC_EXECUTABLE=$GSPC" --env "GSP_SIM_EXECUTABLE=$GSP_SIM" -- node "$GSP_REPO/integrations/codex-mcp/server.js" --workspace "$GSP_WORKSPACE"
codex mcp get esp_gsp
```

In a new session, check `/mcp` and call `gsp_project_context` with `{}`.

For an existing entry, generate the `codex` format and update only the changed paths in
`command`, `args` and the two executable fields under `env`. Keep other settings, including
tool permissions. Check `project.path` in a new session. To unregister, use `codex mcp remove esp_gsp`.

`gsp_verify_interaction` launches the simulator and writes temporary images. Review the request if prompted.
With `codex exec --json`, check each tool call's status. A successful CLI exit can include a denied call.

### Guided checks

For clients with MCP prompts, add `--prompts` to the `config.js` command, update the server entry
and reconnect. Choose `gsp-check`. In `task`, describe a check, such as
“Preview the first frame and report its size”. The prompt supplies tool examples on request.

Check that the client lists `gsp-check` before using a slash command. Some clients send an
unknown command as plain chat. In Gemini CLI 0.74.1 and Qwen Code 0.30.8, use
`/gsp-check --task="Preview the first frame"` to pass the whole request.
Claude Code 2.1.319 accepts `/mcp__esp_gsp__gsp-check preview`. It sends only the first word
as the prompt argument, even inside quotes. For longer tasks, use a prompt form or ask the
model to use the tools directly.

## Verify scenes and interactions

First call `gsp_project_context` with `{}`. If it finds several projects, pass `project` to select one. A prebuilt Bundle with its API sidecar can be previewed without the compiler.

For field lookup, call `gsp_query` with `{"query":"button,slider"}`. The default returns brief cards.
Use up to eight widget names. For syntax examples and effect templates, add `"mode":"guide"`.
Providing `recipe_budget_bytes` also selects guide mode when `mode` is omitted.

For nested scenes, try `{"mode":"guide","query":"container button"}`. The result includes the selected GSPC version and current `parent_name` examples.

For a self-contained 240×240 template, call `gsp_query` with `{"mode":"guide","query":"flip_card"}`. Other choices include `carousel`, `glass`, `charging_orb` and `effect` (shimmer). When the project compiler provides `result.widgets[].recipe`, save its `scene` as `scene.json` in a new directory and write each filename and SVG string from `assets` beside it. Run `gsp_verify` with scene scope. Older compilers may return only a fragment.

Add `"recipe_budget_bytes":65536` in guide mode to compare each unmodified 240×240 template with a 64 KiB limit. Check `reference_fits.rgb565` or `reference_fits.rgb888` on the card. Missing or null values mean unknown. These standalone Host bundle sizes exclude firmware and RAM. Recheck the final target Bundle with `gsp_verify` and `budget_flash_bytes`. For a static readout, set `charging_orb.charging` to false to avoid redrawing a large animated halo.

For an existing scene, use `{"mode":"object","scene":"scenes/main.json","query":"level","property":"value","runtime_property":true}` to inspect the generated setter. Use `{"mode":"api","scene":"scenes/main.json","query":"gsp_main_level_set_value"}` to look up a specific C API. The same tool accepts `mode:"widget"` for field lookup.

- Use `gsp_verify_interaction` with `{"mode":"preview"}` for a first-frame PNG without a tap. Read `visual.screenshot_path` and copy any approved reference into the workspace before using `reference_png`.
- For a manual Studio project, pass `scene` to `gsp_verify`. With one scene, follow `gsp_project_context`'s `next_call`. If the project has no compiler pin, set `GSPC_EXECUTABLE` to the matching compiler and restart the tool server.
  To preview a local build, compile a deployable Bundle in Studio after each edit. Check `success` in
  `.gsp-editor/last-compile.json`. Pass its `bundlePath` as `artifact` and the adjacent `*_gsp.api.json` as `api`
  to `gsp_verify_interaction` in preview mode. This checks the compiled files. Export the source for full Bundle checks.
- For Studio exports, select the directory containing `delivery.json` together with `build-context.json` (source) or `firmware-context.json` (precompiled).
- Studio source exports compile in a temporary directory. If deployment metadata is missing, a plain preview adds it to the temporary copy and reports `preview_only: true`. Use `gsp_verify` for the original size. For taps or a preview size limit, enable `DEPLOYABLE` in the firmware's `gsp_add_bundle`, rebuild, refresh Studio and export again.
- For precompiled exports, the suggested preview checks the delivered Bundle hash and requires only the simulator.
- Tap mode is the default. Provide the target name as `object` and the expected callback name as `callback`. Omit both in preview mode. First-frame previews also work with unnamed widgets.

Select the path from `gsp_project_context` → `scenes`. For the Studio trial export, call `gsp_verify` with `{"scene":"ui/scenes/main.json"}` for compiler and layout diagnostics. Reports include source locations and available suggestions. When the scene belongs to a configured Bundle, the check uses that Bundle's compile options.

For an existing ESP-IDF build, call `gsp_verify` with `{"scope":"bundle","budget_flash_bytes":307200}` to check a Bundle against a 300 KiB budget and get its per-scene resource ledger. Set `build_dir` for an external build and `bundle` when the project registers several Bundles. The budget applies to the packed Bundle. Check the firmware partition size and runtime heap on the target separately.

When the build contains the application binary and flash plan, `report.firmware_budget` lists the existing app image size, its selected app partition and the remaining bytes. It uses the partition table from that build. Measure runtime heap usage on the target.

Build the application, then ask your agent to call `gsp_verify_interaction` with the authored object and callback names.

```json
{
  "object": "counter",
  "callback": "count_tap"
}
```

Use `project` to select an application, `build_dir` for a custom ESP-IDF build directory, and `bundle` to choose a context when the build registers several Bundles. The tool uses the deployable Bundle and API sidecar registered by that build. Rebuild after editing the scene.

For one standalone `*.json` scene directly in `scenes/`, call `gsp_verify_interaction` with `{"mode":"preview"}`
or a named tap. Each call compiles current source in a temporary directory. Include `budget_flash_bytes` to check its size.
To check a specific build instead, run `gspc pack scenes/main.json --deployable --api-header app_gsp.h -o app.gspb` in the workspace.
Pass `"artifact":"app.gspb"` and `"api":"app_gsp.api.json"` with the authored names. The file under `scene0/` lacks the Bundle identity.

For registered Ninja builds, the tool checks the selected build target before and after WASM verification without running any build steps. Rebuild if it reports changed or missing inputs, such as a referenced image. `artifact_freshness.status` is `scene_only` when the Ninja graph is unavailable or the shell sandbox blocks the check.

To also check the initial screen before the tap, add `reference_png` with an approved opaque PNG from the same display profile. Optionally pass `allow_changes: [{"x":16,"y":80,"w":208,"h":20}]`. Pixels outside those regions must match. Omitting the regions compares the whole screen. The simulator must support screenshot comparison version 1.

The optional `visual` result includes pixel counts, unexpected bounds, and paths and SHA256 values for the captured screenshot and diff in a temporary directory. Unexpected pixels fail the tool even when the tap produces the expected callback.

A supporting simulator returns the captured frame's `frame_info` with submitted damage, plus
`visual.first_outside_pixel` with reference and actual RGB values when a pixel fails.
The allowed-change mask applies to the image comparison. The newer GSPC sidecar also provides
`resource_budget` with the same Bundle SHA-256, stored bytes and per-scene resource estimates.
Application RAM peaks require a device measurement. Existing sidecars without the ledger
return `resource_budget.status: "unavailable"`.

Set `budget_flash_bytes` to check the byte size of this exact Bundle in the same call. The report includes `bundle_budget`, and an over-budget Bundle fails verification.

The report returns the simulator version, verified tap, observed callbacks, and the SHA256 of both inputs. For a registered build it includes `artifacts.bundle` and `artifacts.api_json`.
