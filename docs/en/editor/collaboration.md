# AI Collaboration

ESP-GSP Studio supports a file-based collaboration protocol that lets an AI
agent (or external script) edit native GSP scene files while the editor
provides validation, preview and recovery.

The editor coordinates a project-wide **handoff**: it flushes local drafts,
pauses human content editing, lets the external writer modify files, then
validates and reloads the complete batch when the writer finishes.

## Connect an AI assistant in Studio

1. Install Node.js 22 or later. Open a saved project and keep Studio running.
2. Open **AI Collaboration**, choose **Client format**, and review the paths. For [DeepSeek Harness](#deepseek-harness), follow the instructions below. For JSON or TOML, click **Copy MCP configuration** and merge only the `gsp-editor` entry.
3. Ask the assistant to call `get_editor_state` and `get_diagnostics`. Check `root`, the current scene and diagnostics. A client can still list tools when Studio is closed.
4. For a handoff, wait for `begin_batch` to return `batch.id` before writing files. Stop writing and pass that value as `id` to `finish_batch`. If validation fails, call `resume_batch` before editing again.
5. After a successful reload, call `wait_for_preview`. Once `success` is true, call `screenshot_preview`. If the wait fails or the screenshot shows `stale: true`, check `get_diagnostics` before relying on the image.

If the desktop client reports `spawn node ENOENT`, run `node -p process.execPath` in a terminal and
use that path as the launch command. If the client rejects spaces, make `node` available on its `PATH` and restart it.

Run the MCP server where it can read the same project path and reach Studio on `127.0.0.1`.
A remote host or container usually has its own loopback interface.

Keep General JSON for clients that use `mcpServers`. See the [client table](../guide/agent-assisted-ui.md#gsp-mcp)
for other formats and file locations. Use the `gsp-editor` entry from Studio. Skip the installation and
generation commands above the table. Use `gsp-editor` in commands that enable or list the service and check for
20 Studio tools. Skip the registration commands for the on-disk server. If you also use `esp_gsp` for files on disk, approve each server separately.

Continue for VS Code 2.0.0 returns preview status but cannot pass MCP images to the model.
Use `inspect_objects` with `includeScreenshot: false` to check text, source locations and bounds.
Review the image in Studio.

If `get_editor_state.inputPending` is `true`, the user is editing a field. Wait for them to finish even if `dirty` is `false`. Read the document version again before using `select` or `reveal`.

To undo a completed batch or resume interrupted work, see [Recovery](#recovery). AppImage mount paths can change after restart. Copy the configuration again or keep the [standalone scripts](index.md#download) in a fixed location.

Before editing a `goto` action, check `get_editor_state`. The index in
`project.scenePaths` is the zero-based destination `scene`. If the list is
absent, check the selected bundle, missing files and manual preview order.
`scene.swipe` controls leaving a page and `scene.swipe_target` controls entry
by swipe. Both default to enabled. See [Scene settings](operations.md#scene-settings).

## DeepSeek Harness

Harness 0.3.0-rc.4 can use the [native plugin](../guide/agent-assisted-ui.md#deepseek-harness) for files on disk
and Studio for the open scene. Choose one connection method per profile.

- **Web** — In Studio choose **DeepSeek Harness Web**. In Harness, open **Plugins → Experimental plugins** and
  enable **Connectors**. Open **Connectors → Add MCP server → Local command**. Copy the name and launch command.
  Click **Add argument** twice and paste the two paths without quotes, script first and project second.
  Review the command before saving. Click **Test connection** and look for 20 tools.
- **Headless** — In Studio choose **DeepSeek Harness · headless** and click **Copy MCP configuration**.
  Save the YAML locally as `studio.yml`.
  First check that you can chat with the headless profile. This read-only command calls a model.
  The YAML connects Studio to Harness. Keep model credentials out of it.
  Replace the file path and run the check from the open project directory.

```sh
dsh --profile headless --patch "/path/to/studio.yml" --permission-mode read-only "Call get_editor_state and report the project root and document version."
```

To check the connection without a model, use `gsp-agent.cjs status` below.
Verify the returned root, even if the client reports a successful connection. Copy the settings again when
switching projects. Keep local paths private.

If you also use the on-disk plugin, open the new project in Harness too. Before editing,
check `root` from `get_editor_state` and `project.path` from `gsp_project_context` against the intended project.

## Prerequisites

- ESP-GSP Studio must be running with the target project open.
- Node.js 22 or later.
- The collaboration CLI script `gsp-agent.cjs`. It is available from:
  - **Installed application** — shipped in the app's `resources/` directory.
  - **Source checkout** — `scripts/gsp-agent.cjs` in the editor repository.
  - **Standalone download** — [Download collaboration scripts](index.md#download).

After extracting the standalone archive, use the files under `scripts/` and
keep `gsp-editor-mcp.cjs` beside `gsp-agent.cjs`.

## Quick start

Run each step in the same shell. Replace the example paths and keep the quotes for directories containing spaces.

```sh
node "/path/to/gsp-agent.cjs" status "/path/to/My UI"
node "/path/to/gsp-agent.cjs" begin "/path/to/My UI"
```

Wait for `begin` to succeed before editing JSON or assets. Once all writes stop, replace `BATCH_ID` below with the returned `batch.id`. Run `ready` first if you want a review.

```sh
node "/path/to/gsp-agent.cjs" ready "/path/to/My UI" "BATCH_ID"
node "/path/to/gsp-agent.cjs" finish "/path/to/My UI" "BATCH_ID"
```

## CLI commands

### `status`

```sh
node "/path/to/gsp-agent.cjs" status "/path/to/My UI"
```

Reports the current project state, selected Bundle/toolchain and whether an
active collaboration session exists.

### `begin`

```sh
node "/path/to/gsp-agent.cjs" begin "/path/to/My UI"
```

Starts a new collaboration session. The editor flushes any pending human
drafts and enters read-only mode for content. Returns a **batch ID** that
must be used in subsequent commands.

- Retrying `begin` with the same `requestId` returns the original result
  without repeating the snapshot.
- An existing active or interrupted batch must be resolved before starting a
  new one.

### `ready`

```sh
node "/path/to/gsp-agent.cjs" ready "/path/to/My UI" "BATCH_ID"
```

Declares that the external writer has stopped modifying files and captures
the current file state for review. After `ready`, the editor can display
before/after diffs and previews.

Use `resume` to continue writing if more changes are needed.

### `resume`

```sh
node "/path/to/gsp-agent.cjs" resume "/path/to/My UI" "BATCH_ID"
```

Resumes an unfinished batch after `ready`, allowing additional file writes
before calling `ready` or `finish` again.

### `finish`

```sh
node "/path/to/gsp-agent.cjs" finish "/path/to/My UI" "BATCH_ID"
```

Validates the complete project using the selected GSPC and Bundle context,
then reloads the editor.

- `success: true` means the compiler accepted the batch.
- Check `reload.status` separately — a pending or failed reload does not
  undo acceptance. Resolve unsaved edits before calling `retry_reload`. A successful load is never repeated.
- A validation failure keeps the batch and its diagnostics. Call `resume` before fixing files, then call `finish` with a **new** `requestId`.

### `cancel`

```sh
# Keep modified files on disk:
node "/path/to/gsp-agent.cjs" cancel "/path/to/My UI" "BATCH_ID"

# Restore pre-batch files:
node "/path/to/gsp-agent.cjs" cancel "/path/to/My UI" "BATCH_ID" --restore
```

Without `--restore`, modified files remain on disk. With `--restore`, the
editor restores the snapshot taken at `begin`.

### `restore`

```sh
node "/path/to/gsp-agent.cjs" restore "/path/to/My UI" "COMPLETED_BATCH_ID"
```

Restores files from a previously completed batch. Refuses if any affected
files have been modified since the batch.

### `batch_status`

Query the state of a batch by ID after a timeout or interruption. Terminal
results remain readable even after `session.json` is removed.

## Batch scope and limits

- The batch covers regular source files inside the project root.
- **Excluded**: generated/build/cache directories, symbolic links, external
  sources and resources.
- **Snapshot limit**: 128 MiB.
- Shared assets outside the project root can be referenced but must not be
  edited as part of this project-local batch.

## Recovery

Reopen the project in Studio and check the collaboration banner. An active batch
keeps the editor read-only.

- **The agent stopped during a batch.** Follow the [editor banner](#editor-banner)
  instructions to verify, keep or discard the changes.
- **A restore was interrupted.** Resume it from the banner. Studio records progress
  for each file so it can continue after a restart.
- **The batch is complete.** With no active batch, open **Collaboration History and Recovery**
  or use the CLI `restore` command. If a file has changed since the batch, Studio blocks
  the restore to protect later edits.

## MCP connection

For AI agents that support MCP (Model Context Protocol), Studio also provides
an MCP stdio adapter:

```json
{
  "mcpServers": {
    "gsp-editor": {
      "command": "node",
      "args": [
        "/path/to/gsp-editor-mcp.cjs",
        "/path/to/project"
      ]
    }
  }
}
```

The adapter script is available from:
- **Installed application** — `resources/gsp-editor-mcp.cjs`.
- **Source checkout** — `scripts/gsp-editor-mcp.cjs`.
- **Standalone download** — [Download collaboration scripts](index.md#download).

MCP tools include:

| Tool | Purpose |
|---|---|
| `get_editor_state` | Project state, toolchain, active document |
| `get_diagnostics` | Compiler diagnostics for the current scene |
| `screenshot_preview` | Capture a rendered preview PNG |
| `wait_for_preview` | Wait until the preview finishes rendering |
| `select` | Select a widget by index (requires current document version) |
| `reveal` | Scroll the canvas to reveal a widget |
| `begin_batch` | Start a collaboration session |
| `ready_batch` | Declare writes complete for review |
| `resume_batch` | Resume writing after `ready` |
| `finish_batch` | Validate and accept the batch |
| `cancel_batch` | Cancel the session |
| `restore_batch` | Restore files from a completed batch |

The adapter shares the authenticated local editor service with the CLI.
The private HTTP bridge is not a public MCP HTTP endpoint.

## Collaboration skill

The Studio scripts ZIP and packaged applications include
`skills/gsp-editor-collaboration/SKILL.md`. Install it in your agent's skill directory to provide the
editor handoff and evidence workflow:

```sh
mkdir -p ~/.codex/skills
cp -R "/path/to/gsp-editor/skills/gsp-editor-collaboration" ~/.codex/skills/
```

## Editor banner

If the banner shows **Take Over Stopped Batch…**, stop the agent and all other writers
before selecting it. A disconnect or timeout does not guarantee that writing has stopped.
Confirm with **Writing Has Stopped** to capture the changes.

Once Studio records that writing has stopped through `ready` or manual takeover, choose a batch action.

- **Complete and Verify** — accept the changes and reload if the project passes validation. Failed validation leaves the batch open.
- **End and Keep Files** — close without validation. Leave the project files as they are on disk.
- **Restore Files from Before Handoff** — restore source files from the snapshot and remove files added by the batch.

If a restore or an editor file operation was interrupted, only **Restore Files from Before Handoff**
is available to resolve the batch. It resumes an interrupted restore.

## Best practices

1. Always call `begin` and wait for success before writing files.
2. Preserve unknown JSON fields and existing resource paths when editing.
3. Use `ready` before `finish` so the editor can capture review snapshots.
4. If validation fails, check diagnostics and call `resume` before editing. Use a new `requestId` for the next `finish`.
5. For large changes, consider a separate worktree with its own build context.
6. Do not edit files outside the project root as part of a batch.
