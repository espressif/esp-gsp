# ESP-GSP for DeepSeek Harness

Query GSP widgets and generated C APIs, verify scenes and Bundle budgets, or build an ESP-IDF application from Harness.

## Install

Use DeepSeek Harness 0.2.2-rc.5. From the ESP-GSP source checkout, install the plugin in the profile you use.

```sh
dsh plugin --profile web add ./integrations/deepseek-harness
```

Restart Harness and open the application directory. Replace `web` with your profile name if needed. To install on another machine, run `npm pack ./integrations/deepseek-harness` and pass the resulting `.tgz` to the same `dsh plugin add` command.

## Use

| Tool | What it does |
| --- | --- |
| `gsp_project_context` | Finds the project, compiler, configured target and registered Bundles. If there are several applications, pick one with `project`. |
| `gsp_query` | Looks up widgets and properties, or finds the C API for an object or callback. A registered scene can use its Bundle's shared components and configuration. |
| `gsp_verify` | Checks a scene or the recorded Bundle configuration and optional byte budget. Use `scope: "firmware"` to run the ESP-IDF build. |

> Find this project's slider fields, verify its Bundle, and report the configured target and Bundle size.

Use `build_dir` for a custom `idf.py -B` directory, and `bundle` when a scene belongs to several Bundles. The plugin reuses the project's GSPC selection, including `GSP_TOOLS_DIR`, a `GSPC_EXECUTABLE` override or its version pin. Start Harness from an activated ESP-IDF environment for firmware builds.

Fast checks mark the recorded Bundle snapshot as `untracked` in `configuration.freshness`. Known configuration changes return `stale_bundle_context` with the affected file. Build the Bundle after changing its CMake registration or target settings. Reconfiguring CMake alone does not refresh the snapshot. Changes to an existing scene can reuse its configuration.

If a firmware build reports that ccache cannot write its temporary files in the Harness sandbox, start Harness with `IDF_CCACHE_ENABLE=0` and retry.

Run `npm --prefix integrations/deepseek-harness test` for the host unit tests.
