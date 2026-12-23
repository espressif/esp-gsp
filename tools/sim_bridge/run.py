#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
"""Build and run the native backend with sim_host; stop both on exit."""
from __future__ import annotations

import argparse
import json
import locale
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import webbrowser

# Importing the sibling helper must not add cache files to managed_components.
sys.dont_write_bytecode = True
from build import ROOT, add_build_arguments, build_project, executable, validate_backend_manifest
from rpc_client import connect
import scenario


def _configure_cli_output() -> None:
    # Windows pipes and log files may default to a code page that cannot
    # represent the project path. Leave the console's Unicode handling alone.
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure") and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def _tool_text(data: bytes) -> str:
    # GSP tools emit UTF-8. Native wrappers may report errors in the local encoding.
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode(locale.getpreferredencoding(False), errors="replace")
    return text.replace("\r\n", "\n")


def component_version(component: Path) -> str:
    text = (component / "idf_component.yml").read_text(encoding="utf-8")
    match = re.search(r'''^version:\s*["']?([0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.+-]+)?)["']?\s*(?:#.*)?$''', text, re.MULTILINE)
    if not match:
        raise RuntimeError("Cannot read ESP-GSP version from idf_component.yml")
    return match.group(1)


def tools_dir_binary(tool_names: tuple[str, ...]) -> Path | None:
    """Resolve an offline tool binary from GSP_TOOLS_DIR (or GSP_TOOLS_DIR/bin)."""
    raw = os.environ.get("GSP_TOOLS_DIR")
    if not raw:
        return None
    base = Path(raw).expanduser().resolve()
    suffixes = (".exe", "") if os.name == "nt" else ("",)
    for folder in (base, base / "bin"):
        for name in tool_names:
            for suffix in suffixes:
                candidate = folder / (name + suffix)
                if candidate.is_file():
                    return candidate
    raise RuntimeError(
        f"GSP_TOOLS_DIR ({base}) does not contain any of {', '.join(tool_names)}"
    )


def simulator_command(override: str | None, version: str | None, component: Path) -> list[str]:
    if override:
        return [executable(override, "sim")]
    if not version:
        offline = tools_dir_binary(("gsp_sim_host", "sim"))
        if offline is not None:
            return [str(offline)]
        version = component_version(component)
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.+-]+)?", version):
        raise RuntimeError("Simulator version must be an exact version, e.g. 1.1.0")
    return [sys.executable, "-m", "gsp.execute", "--version", version, "sim"]


def gspc_command(override: str | None, component: Path, project_root: Path | None = None) -> list[str]:
    """Resolve gspc using the same priority as cmake/gsp_toolchain.cmake."""
    if override:
        return [executable(override, "gspc")]
    offline = tools_dir_binary(("gspc",))
    roots = [project_root, Path.cwd(), component]
    version_file = next((r / ".gspc_version" for r in roots if r and (r / ".gspc_version").is_file()), None)
    if version_file is None:
        if offline is not None:
            return [str(offline)]
        source_dev = component / "ci" / "gspc-dev"
        if source_dev.is_file() and (component / "tools" / "gspc" / "Cargo.toml").is_file():
            release_bin = component / "tools" / "gspc" / "target" / "release" / (
                "gspc.exe" if os.name == "nt" else "gspc"
            )
            if release_bin.is_file():
                return [str(release_bin)]
            return [str(source_dev)]
        raise RuntimeError(
            "Cannot locate gspc: pass --gspc / GSPC_EXECUTABLE, or run inside a packaged "
            "component with .gspc_version and esp-gsp-tools installed."
        )
    version = version_file.read_text(encoding="utf-8").strip()
    if not version:
        raise RuntimeError(f"Empty compiler version pin: {version_file}")
    if offline is not None:
        try:
            probe = subprocess.run([str(offline), "--version"], capture_output=True, check=False)
        except OSError as error:
            raise RuntimeError(f"Cannot run GSP_TOOLS_DIR compiler {offline}: {error}") from error
        reported = _tool_text(probe.stdout).strip()
        if probe.returncode != 0 or reported != f"gspc {version}":
            raise RuntimeError(
                f"GSP_TOOLS_DIR compiler {offline} reported {reported!r} (exit {probe.returncode}); "
                f"expected 'gspc {version}' from {version_file}."
            )
        return [str(offline)]
    on_path = shutil.which("gspc")
    if on_path:
        probe = subprocess.run([on_path, "--version"], capture_output=True, check=False)
        if probe.returncode == 0 and _tool_text(probe.stdout).strip() == f"gspc {version}":
            return [str(Path(on_path).resolve())]
    return [sys.executable, "-m", "gsp.execute", "--version", version, "gspc"]


def parse_depfile(path: Path) -> set[Path]:
    """Parse Makefile depfile written by `gspc pack --depfile` into tracked asset paths."""
    if not path.is_file():
        return set()
    raw = path.read_text(encoding="utf-8", errors="replace").replace("\\\r\n", " ").replace("\\\n", " ")
    _, _, deps = raw.partition(": ")
    paths: set[Path] = set()
    token: list[str] = []
    escaped = False
    # GSPC doubles literal dollars and leaves Unicode whitespace in filenames.
    for ch in deps.replace("$$", "$"):
        if escaped:
            token.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch in " \t\r\n":
            if token:
                paths.add(Path("".join(token)))
                token.clear()
        else:
            token.append(ch)
    if token:
        paths.add(Path("".join(token)))
    return paths


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def file_signature(paths: set[Path], observed: dict | None = None) -> dict[Path, tuple[int, int] | None]:
    # Preserve stamps from before packing. A save during the build or
    # simulator startup must still trigger the next poll.
    sig: dict[Path, tuple[int, int] | None] = {}
    for p in sorted(paths):
        if observed is not None and p in observed:
            sig[p] = observed[p]
            continue
        try:
            st = p.stat()
            sig[p] = (st.st_mtime_ns, st.st_size)
        except OSError:
            sig[p] = None
    return sig


def scene_host_command(host: list[str], bundle: Path, api_json: Path | None,
                       args: argparse.Namespace, ready: Path | None,
                       *, visual_port: int | None = None) -> list[str]:
    """Build a standalone sim_host invocation for direct scene preview (no C backend)."""
    frames = str(args.frames) if args.headless else "0"
    command = [*host, "--bundle", str(bundle), "--frames", frames]
    if ready is not None:
        command += ["--ready-file", str(ready)]
    if not args.headless:
        port = visual_port if visual_port is not None else getattr(args, "visual_port", None)
        if port is not None:
            command += ["--visual-listen", f"127.0.0.1:{port}"]
    else:
        command.append("--headless")
        if getattr(args, "dump", None) is not None:
            dump_path = Path(args.dump).resolve()
            command += ["--dump", str(dump_path), "--dump-format", "png"]
    api_port = getattr(args, "api_port", None)
    if api_port is not None:
        command += ["--api-listen", f"tcp://127.0.0.1:{api_port}"]
    if getattr(args, "input_mode", None) is not None:
        command += ["--input-mode", args.input_mode]
    if api_json is not None and api_json.is_file():
        command += ["--api-json", str(api_json)]
    font = dynamic_font_path(getattr(args, "dynamic_font", None))
    if font is not None:
        command += ["--dynamic-font", str(font)]
    catalog = font_asset_path(getattr(args, "font_catalog", None), "Font catalog")
    if catalog is not None:
        command += ["--font-catalog", str(catalog)]
    return command


def pack_preview_scenes(gspc: list[str], scenes: list[Path], out_dir: Path,
                        args: argparse.Namespace) -> tuple[Path, Path | None, set[Path]]:
    bundle = out_dir / "preview.gspb"
    depfile = out_dir / "preview.d"
    api_header = out_dir / "preview_gsp.h"
    cmd = [*gspc, "pack", *(str(s) for s in scenes), "--deployable",
           "-o", str(bundle), "--depfile", str(depfile),
           "--api-header", str(api_header), "--symbol", "preview"]
    if getattr(args, "components_dir", None):
        cmd += ["--components-dir", str(Path(args.components_dir).resolve())]
    if getattr(args, "profile", None):
        cmd += ["--profile", str(Path(args.profile).resolve())]
    else:
        cmd += ["--pixel-format", getattr(args, "pixel_format", "rgb565")]
    if getattr(args, "i18n", None):
        i18n_path = Path(args.i18n).resolve()
        locale = getattr(args, "locale", None)
        if not locale:
            raise RuntimeError("--i18n requires --locale")
        cmd += ["--i18n", str(i18n_path), "--locale", str(locale)]
        if getattr(args, "fallback_locale", None):
            cmd += ["--fallback-locale", str(args.fallback_locale)]
        if getattr(args, "i18n_strict", False):
            cmd += ["--i18n-strict"]
    result = subprocess.run(cmd, capture_output=True, check=False)
    if result.returncode != 0:
        detail = _tool_text(result.stderr or result.stdout).strip()
        raise RuntimeError(f"gspc pack failed ({result.returncode}):\n{detail}")
    if result.stderr:
        print(_tool_text(result.stderr), end="", file=sys.stderr, flush=True)
    tracked = {s.resolve() for s in scenes} | parse_depfile(depfile)
    if getattr(args, "components_dir", None):
        cdir = Path(args.components_dir).resolve()
        if cdir.is_dir():
            tracked |= {p.resolve() for p in cdir.rglob("*.json") if p.is_file()}
    if getattr(args, "i18n", None):
        i18n_path = Path(args.i18n).resolve()
        if i18n_path.is_dir():
            tracked |= {p.resolve() for p in i18n_path.glob("*.json") if p.is_file()}
        elif i18n_path.is_file():
            tracked.add(i18n_path)
    api_json = out_dir / "preview_gsp.api.json"
    return bundle, (api_json if api_json.is_file() else None), tracked


def dynamic_font_path(value: str | Path | None) -> Path | None:
    """Return a host-safe font path, failing before the simulator is started."""
    return font_asset_path(value, "Dynamic font")


def font_asset_path(value: str | Path | None, label: str) -> Path | None:
    if value is None:
        return None
    path = Path(value).expanduser()
    try:
        path = path.resolve(strict=True)
    except OSError as exc:
        raise RuntimeError(f"{label} not found: {path}") from exc
    if not path.is_file():
        raise RuntimeError(f"{label} is not a regular file: {path}")
    if path.stat().st_size == 0:
        raise RuntimeError(f"{label} file is empty: {path}")
    return path


def host_command(host: list[str], manifest: dict, args: argparse.Namespace, ready: Path,
                 *, loader_supported: bool = True) -> list[str]:
    """Build the sim_host command before it creates the UI/runtime instance."""
    validate_backend_manifest(manifest)
    command = [*host, "--bundle", manifest["bundle"], "--frames", "0",
               "--backend-required", "--ready-file", str(ready)]
    backend_port = getattr(args, "backend_port", None)
    socket_backend = getattr(args, "socket_backend", False) or backend_port is not None or not loader_supported
    if socket_backend:
        command += ["--backend-idle-timeout", "30"]
        if backend_port is None:
            command.append("--backend-enable")
        else:
            command += ["--backend-listen", f"tcp://127.0.0.1:{backend_port}"]
    else:
        library = Path(manifest["backend_library"]).resolve(strict=True)
        if not library.is_file():
            raise RuntimeError(f"Backend library is not a regular file: {library}")
        command += ["--backend-library", str(library)]
    for field, option, prefix in (("api_port", "--api-listen", "tcp://127.0.0.1:"),
                                  ("visual_port", "--visual-listen", "127.0.0.1:")):
        port = getattr(args, field, None)
        if port is not None:
            command += [option, f"{prefix}{port}"]
    if getattr(args, "input_mode", None) is not None:
        command += ["--input-mode", args.input_mode]
    if manifest.get("api_json"):
        sidecar = Path(manifest["api_json"]).resolve(strict=True)
        if not sidecar.is_file():
            raise RuntimeError(f"API sidecar is not a regular file: {sidecar}")
        command += ["--api-json", str(sidecar)]
    font = dynamic_font_path(args.dynamic_font)
    if font is not None:
        # sim_host reads this before load_with_config(), which mirrors applying
        # a device font-file configuration before esp_gsp_start().
        command += ["--dynamic-font", str(font)]
    catalog = font_asset_path(getattr(args, "font_catalog", None), "Font catalog")
    if catalog is not None:
        command += ["--font-catalog", str(catalog)]
    if args.headless:
        command.append("--headless")
    return command


def owns_simulator(parent_pid: int, pid: int) -> bool:
    if os.name != "nt":
        return os.getpgid(pid) == parent_pid
    # Use the OS process tree rather than trusting an arbitrary PID from JSON.
    # No extra Python package is needed on Windows.
    import ctypes
    from ctypes import wintypes

    class ProcessEntry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD),
                    ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                    ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                    ("parent", wintypes.DWORD), ("priority", wintypes.LONG),
                    ("flags", wintypes.DWORD), ("exe", wintypes.WCHAR * 260)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    for name in ("Process32FirstW", "Process32NextW"):
        function = getattr(kernel, name)
        function.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
        function.restype = wintypes.BOOL
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    parents = {}
    try:
        entry = ProcessEntry()
        entry.size = ctypes.sizeof(entry)
        present = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while present:
            parents[entry.pid] = entry.parent
            present = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    visited = set()
    while pid and pid not in visited:
        if pid == parent_pid:
            return True
        visited.add(pid)
        pid = parents.get(pid, 0)
    return False


def wait_ready(proc: subprocess.Popen, path: Path, timeout: float, *,
               managed: bool = False, require_backend: bool = True) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"sim_host exited before becoming ready ({proc.returncode})")
        try:
            info = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            time.sleep(0.05)
            continue
        if not isinstance(info, dict):
            raise RuntimeError("Incompatible sim_host readiness metadata")
        socket_ready = (info.get("backend_mode", "socket") == "socket" and
                        isinstance(info.get("backend"), str) and
                        info["backend"].startswith("tcp://127."))
        library_ready = (info.get("backend_mode") == "library" and
                         info.get("dynamic_backend_abi_version") == 1 and
                         isinstance(info.get("backend_library"), str) and
                         bool(info["backend_library"]))
        backend_ok = (socket_ready or library_ready) if require_backend else True
        if (info.get("version") != 1 or info.get("bridge_version") != 1 or
                type(info.get("pid")) is not int or info["pid"] <= 0 or
                (not managed and info["pid"] != proc.pid) or not backend_ok):
            raise RuntimeError("Incompatible sim_host readiness metadata")
        # gsp.execute waits for a child simulator, so its PID is not the PID in
        # ready.json. On POSIX both must belong to the session we just created.
        if managed and not owns_simulator(proc.pid, info["pid"]):
            raise RuntimeError("Simulator readiness came from outside the owned process tree")
        return info
    raise RuntimeError("Timed out waiting for sim_host; use a release with --ready-file and bridge_version=1")


def start(command: list[str], **kwargs) -> subprocess.Popen:
    if os.name == "nt":
        return subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, **kwargs)
    return subprocess.Popen(command, start_new_session=True, **kwargs)


def stop(proc: subprocess.Popen | None, *, tree: bool = False, child_pid: int | None = None) -> None:
    if proc is None:
        return
    if tree and os.name == "nt":
        # Stop the manager and its child together, not just the Python wrapper.
        # A successfully read private readiness file also identifies our host
        # if the manager unexpectedly exited first.
        pid = proc.pid if proc.poll() is None else child_pid
        if pid:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    elif tree:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    elif proc.poll() is None:
        proc.terminate()
    try:
        proc.wait(timeout=6)
    except subprocess.TimeoutExpired:
        if tree and os.name != "nt":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
        proc.wait()
    if tree and os.name != "nt":
        # A wrapper may exit before a child that ignores SIGTERM. Do not leak
        # that process merely because Popen.wait() only waited for the wrapper.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def simulator_env(args: argparse.Namespace) -> dict[str, str]:
    env = os.environ.copy()
    cache = getattr(args, "runtime_cache", None)
    if cache:
        env["_GSP_SIM_SESSION_CACHE"] = cache
    else:
        env.pop("_GSP_SIM_SESSION_CACHE", None)
    return env


def probe_simulator(command: list[str], timeout: float, *, env=None) -> subprocess.CompletedProcess:
    proc = start(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
        return subprocess.CompletedProcess(command, proc.returncode, _tool_text(stdout), _tool_text(stderr))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Simulator preflight timed out; check tool installation and startup") from exc
    finally:
        stop(proc, tree=True)
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()


def simulator_preflight(host: list[str], component: Path, timeout: float, *, env=None) -> dict:
    """Observe tool identity; equal versions do not prove API compatibility."""
    result = probe_simulator([*host, "--capabilities"], timeout, env=env)
    if result.returncode:
        raise RuntimeError(f"Simulator preflight failed ({result.returncode}): {result.stderr.strip()}")
    try:
        capabilities = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Simulator preflight did not return capability JSON") from exc
    if not isinstance(capabilities, dict) or not isinstance(capabilities.get("runtime_version"), str):
        raise RuntimeError("Simulator preflight is missing runtime_version")
    expected = component_version(component)
    if "dynamic_backend_loader_supported" in capabilities and not isinstance(capabilities["dynamic_backend_loader_supported"], bool):
        raise RuntimeError("Simulator returned an invalid shared-library loader capability")
    observed = capabilities["runtime_version"]
    if observed != expected:
        print(f"sim_bridge: component {expected}, simulator runtime {observed}; versions differ. "
              "Use matching tools before accepting application behavior.", file=sys.stderr)
    return {"component_version": expected, "simulator": capabilities,
            "version_match": observed == expected}


def port_number(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("port must be an integer from 0 to 65535") from exc
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be from 0 to 65535")
    return port


def validate_session(args: argparse.Namespace) -> None:
    ports = [getattr(args, name, None) for name in ("api_port", "backend_port", "visual_port")]
    fixed = [port for port in ports if port not in (None, 0)]
    if len(set(fixed)) != len(fixed):
        raise RuntimeError("API, backend and visual ports must be distinct (0 allocates a free port)")
    if args.headless and getattr(args, "visual_port", None) is not None:
        raise RuntimeError("--visual-port cannot be used with --headless")


def prepare_scenario(args: argparse.Namespace) -> None:
    if getattr(args, "overwrite_report", False) and args.report_dir is None:
        raise ValueError("--overwrite-report requires --report-dir")
    if args.scenario is None:
        if args.report_dir is not None:
            raise ValueError("--report-dir requires --scenario")
        return
    args.scenario_plan = scenario.load(args.scenario)
    if args.duration or args.input_mode not in (None, "api-exclusive"):
        raise ValueError("--scenario requires API input ownership and cannot be combined with --duration")
    if args.report_dir is not None and args.report_dir.exists():
        if not args.overwrite_report:
            raise ValueError("--report-dir must be a new directory; previous reports are preserved")
        previous = args.report_dir.resolve()
        if any(previous in Path(step["reference"]).parents for step in args.scenario_plan["steps"]
               if "reference" in step):
            raise ValueError("place reference screenshots outside the report directory being overwritten")
        args.scenario_output = scenario.output_directory({}, args.report_dir, overwrite=True)
    args.api_port = 0 if args.api_port is None else args.api_port
    args.input_mode = "api-exclusive"
    args.headless = args.no_browser = True


def report_scenario_startup_failure(args: argparse.Namespace, error: Exception,
                                    started: float, manifest: dict | None,
                                    prepared) -> None:
    """Honor an explicit report directory when a valid scenario never starts."""
    plan = getattr(args, "scenario_plan", None)
    if args.report_dir is None or plan is None or getattr(args, "scenario_started", False):
        return
    try:
        # Reuse only a directory created by this invocation. An existing path
        # rejected during argument validation must remain untouched.
        output = getattr(args, "scenario_output", None)
        if output is None:
            output = scenario.output_directory({}, args.report_dir)
        report = {"schema_version": 1, "status": "fail", "scenario": plan,
                  "steps": [], "error": str(error),
                  "elapsed_seconds": round(time.monotonic() - started, 3),
                  "evidence_scope": scenario.STARTUP_EVIDENCE_SCOPE}
        if manifest is not None:
            report["manifest"] = manifest
        if prepared is not None:
            report["tool_contract"] = prepared[1]
        if "checks" in plan:
            report["check_coverage"] = scenario.check_coverage(plan, [])
        with (output / "report.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except Exception:
        # A best-effort report must not replace the original startup error.
        pass


def simulator_state(host: list[str], component: Path):
    """Identify this invocation's selection without retaining a tool cache."""
    try:
        status = Path(host[0]).stat()
        return (component.resolve(), component_version(component), tuple(host),
                status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns)
    except OSError:
        return None


def prepare_simulator(args: argparse.Namespace, component: Path, prepared=None):
    host = simulator_command(args.host, args.sim_version, component)
    state = simulator_state(host, component)
    if prepared is not None and state is not None and state == prepared[2]:
        contract = prepared[1]
    else:
        print("Checking simulator...", flush=True)
        contract = simulator_preflight(host, component, args.startup_timeout, env=simulator_env(args))
    plan = getattr(args, "scenario_plan", None)
    if plan is not None and not contract["version_match"]:
        raise RuntimeError("scenario acceptance requires matching component and simulator versions")
    return host, contract, state


def run_backend(args: argparse.Namespace, manifest: dict, *, prepared=None) -> int:
    validate_session(args)
    host, contract, _ = prepare_simulator(args, Path(manifest["component_root"]), prepared)
    plan = getattr(args, "scenario_plan", None)
    print("Tool contract: " + json.dumps(contract, sort_keys=True), flush=True)
    sim = backend = None
    info = {}
    with tempfile.TemporaryDirectory(prefix="gsp-sim-bridge-") as temporary:
        ready = Path(temporary) / "ready.json"
        loader_supported = contract["simulator"].get("dynamic_backend_loader_supported", True)
        if not loader_supported and not getattr(args, "socket_backend", False):
            print("sim_bridge: simulator uses Socket Backend because shared-library loading is unavailable", flush=True)
        command = host_command(host, manifest, args, ready, loader_supported=loader_supported)
        try:
            sim = start(command, env=simulator_env(args))
            info = wait_ready(sim, ready, args.startup_timeout, managed=not args.host)
            if info.get("backend_mode", "socket") == "socket":
                backend_command = [manifest["executable"], "--endpoint", info["backend"]]
                if args.duration:
                    backend_command += ["--duration-ms", str(max(1, round(args.duration * 1000)))]
                backend = start(backend_command)
            session = {"phase": "backend_spawned" if backend else "backend_loaded",
                       "listeners": info, "bundle": manifest["bundle"],
                       "api_json": manifest.get("api_json")}
            if manifest.get("context"):
                session["context"] = manifest["context"]
            if backend is not None:
                session["backend_pid"] = backend.pid
            print("Session: " + json.dumps(session, sort_keys=True), flush=True)
            if plan is not None:
                endpoint = info.get("api", "")
                match = re.fullmatch(r"tcp://127\.0\.0\.1:([0-9]+)", endpoint)
                if not match:
                    raise RuntimeError("scenario requires a loopback TCP API endpoint from sim_host")
                output = getattr(args, "scenario_output", None) or scenario.output_directory(manifest, args.report_dir)
                args.scenario_output = output
                print(f"Scenario report: {output / 'report.json'}", flush=True)

                def finish_session():
                    nonlocal backend
                    if backend is not None:
                        # Keep the host alive for the application's final RPCs.
                        status = backend.poll()
                        stop(backend, tree=True)
                        # Windows forcibly terminates a still-running process.
                        if os.name != "nt":
                            status = backend.returncode
                        backend = None
                        if status:
                            raise RuntimeError(f"Socket Backend exited with status {status}")
                    if sim.poll() not in (None, 0):
                        raise RuntimeError(f"sim_host exited with status {sim.returncode}")

                with connect(port=int(match[1])) as peer:
                    args.scenario_started = True
                    scenario.execute(peer, plan, output, manifest, contract, finish=finish_session)
                print(f"Scenario passed: {output / 'report.json'}", flush=True)
                return 0
            if info.get("api"):
                print(f"API: {info['api']}", flush=True)
            if info.get("browser"):
                print(f"Preview: {info['browser']}", flush=True)
                if not args.no_browser:
                    webbrowser.open(info["browser"])
            if backend is not None:
                while sim.poll() is None:
                    status = backend.poll()
                    if status is not None:
                        if status == 0:
                            return 0
                        # A clean simulator shutdown can close the Backend's
                        # transport before its process has finished exiting.
                        # Preserve an application failure if the host stays up.
                        try:
                            sim.wait(timeout=1)
                        except subprocess.TimeoutExpired:
                            return status
                        break
                    time.sleep(0.05)
                if sim.returncode == 0:
                    print("sim_bridge: simulator closed normally", flush=True)
                return sim.returncode
            deadline = time.monotonic() + args.duration if args.duration else None
            while sim.poll() is None and (deadline is None or time.monotonic() < deadline):
                time.sleep(0.05)
            return 0 if sim.poll() is None else sim.returncode
        finally:
            stop(backend, tree=True)
            stop(sim, tree=True, child_pid=info.get("pid"))


def run_scene_preview(args: argparse.Namespace) -> int:
    """Pack scene JSONs and run sim_host directly, optionally watching for edits."""
    started = time.monotonic()
    validate_session(args)
    scenes = [Path(s).resolve() for s in args.scenes]
    for s in scenes:
        if not s.is_file():
            raise RuntimeError(f"Scene file not found: {s}")
    if args.watch and args.headless:
        raise RuntimeError("--watch cannot be used with --headless")
    if args.dump is not None and not args.headless:
        raise RuntimeError("--dump requires --headless")
    component = Path(args.component_dir or ROOT).resolve()
    gspc = gspc_command(args.gspc, component, scenes[0].parent)
    host, contract, _ = prepare_simulator(args, component)
    label = ", ".join(s.name for s in scenes)
    print(f"Preview target: {label}", flush=True)
    print("Tool contract: " + json.dumps(contract, sort_keys=True), flush=True)

    visual_port = None
    if not args.headless:
        if args.visual_port not in (None, 0):
            visual_port = args.visual_port
        elif args.watch:
            visual_port = pick_free_port()

    with tempfile.TemporaryDirectory(prefix="gsp-scene-preview-") as temporary:
        temp_root = Path(temporary)

        def compile_stage() -> tuple[Path, Path | None, set[Path]]:
            stage = Path(tempfile.mkdtemp(prefix="stage-", dir=temp_root))
            try:
                return pack_preview_scenes(gspc, scenes, stage, args)
            except BaseException:
                shutil.rmtree(stage)
                raise

        last_sig = file_signature(set(scenes)) if args.watch else {}
        bundle, api_json, tracked = compile_stage()
        if args.watch:
            last_sig = file_signature(tracked, last_sig)
        if args.headless:
            command = scene_host_command(host, bundle, api_json, args, None)
            proc = start(command, env=simulator_env(args))
            try:
                rc = proc.wait(timeout=args.startup_timeout)
            finally:
                stop(proc, tree=True)
            if rc == 0 and args.dump is not None:
                print(f"Saved screenshot: {Path(args.dump).resolve()}", flush=True)
            return rc

        sim: subprocess.Popen | None = None
        info: dict = {}
        browser_opened = False

        def launch(cur_bundle: Path, cur_api: Path | None) -> tuple[subprocess.Popen, dict]:
            ready = cur_bundle.parent / "ready.json"
            ready.unlink(missing_ok=True)
            command = scene_host_command(
                host, cur_bundle, cur_api, args, ready, visual_port=visual_port
            )
            proc = start(command, env=simulator_env(args))
            try:
                meta = wait_ready(
                    proc, ready, args.startup_timeout,
                    managed=not args.host, require_backend=False,
                )
            except BaseException:
                stop(proc, tree=True)
                raise
            return proc, meta

        try:
            sim, info = launch(bundle, api_json)
            url = info.get("browser", "")
            elapsed_ms = (time.monotonic() - started) * 1000
            print(f"Preview ready ({elapsed_ms:.0f} ms): {url} [{label}]", flush=True)
            if url and not args.no_browser and not browser_opened:
                webbrowser.open(url)
                browser_opened = True

            if not args.watch:
                deadline = time.monotonic() + args.duration if args.duration else None
                while sim.poll() is None and (deadline is None or time.monotonic() < deadline):
                    time.sleep(0.05)
                return 0 if sim.poll() is None else sim.returncode

            print(f"Watching {len(tracked)} file(s) for changes (Ctrl-C to stop)...", flush=True)
            deadline = time.monotonic() + args.duration if args.duration else None
            while sim.poll() is None and (deadline is None or time.monotonic() < deadline):
                time.sleep(0.3)
                cur_sig = file_signature(tracked)
                if cur_sig == last_sig:
                    continue
                last_sig = cur_sig
                started = time.monotonic()
                try:
                    new_bundle, new_api, new_tracked = compile_stage()
                except RuntimeError as err:
                    print(f"[watch] rebuild failed (keeping current preview active):\n{err}",
                          file=sys.stderr, flush=True)
                    continue
                new_sig = file_signature(new_tracked, cur_sig)
                stop(sim, tree=True, child_pid=info.get("pid"))
                sim = None
                try:
                    sim, info = launch(new_bundle, new_api)
                except (RuntimeError, OSError) as err:
                    shutil.rmtree(new_bundle.parent)
                    print(f"[watch] preview launch failed (restoring last preview): {err}",
                          file=sys.stderr, flush=True)
                    sim, info = launch(bundle, api_json)
                    continue
                shutil.rmtree(bundle.parent)
                bundle, api_json = new_bundle, new_api
                tracked = new_tracked
                last_sig = new_sig
                elapsed_ms = (time.monotonic() - started) * 1000
                print(f"[watch] reloaded in {elapsed_ms:.0f} ms -> {info.get('browser', url)} [{label}]",
                      flush=True)
            return 0 if sim is None or sim.poll() is None else sim.returncode
        finally:
            stop(sim, tree=True, child_pid=info.get("pid"))


def add_run_arguments(parser: argparse.ArgumentParser) -> None:
    add_build_arguments(parser, require_project=False)
    parser.add_argument("--scenes", type=Path, nargs="+",
                        help="Preview one or more scene JSON files directly without a CMake/C backend project")
    parser.add_argument("--watch", action="store_true",
                        help="Rebuild and live-reload the browser preview whenever watched scenes or assets change (requires --scenes)")
    parser.add_argument("--profile", type=Path,
                        help="Optional GSPC profile YAML for --scenes preview")
    parser.add_argument("--pixel-format", choices=("rgb565", "rgb888"), default="rgb565",
                        help="Pixel format for --scenes preview when --profile is omitted (default: rgb565)")
    parser.add_argument("--components-dir", type=Path,
                        help="Reusable components directory for --scenes preview")
    parser.add_argument("--i18n", type=Path,
                        help="Translation catalog JSON file or <locale>.json directory for --scenes preview")
    parser.add_argument("--locale",
                        help="Target locale for --i18n preview (e.g. en, zh-CN, ar)")
    parser.add_argument("--fallback-locale",
                        help="Fallback locale when a translation key is absent in --locale")
    parser.add_argument("--i18n-strict", action="store_true",
                        help="Treat missing translations as fatal errors during --scenes preview")
    parser.add_argument("--dump", type=Path,
                        help="Save final PNG screenshot in --scenes --headless mode")
    parser.add_argument("--frames", type=int, default=3,
                        help="Frame count for --scenes --headless mode (default: 3)")
    parser.add_argument("--host", default=os.environ.get("GSP_SIM_EXECUTABLE") or
                        os.environ.get("GSP_SIM_HOST_EXECUTABLE"))
    parser.add_argument("--sim-version", default=os.environ.get("GSP_SIM_VERSION"),
                        help="Override simulator version; default is the linked ESP-GSP component version")
    parser.add_argument("--dynamic-font", default=os.environ.get("GSP_SIM_DYNAMIC_FONT") or None,
                        help="Optional missing-glyph fallback font with TrueType or CFF outlines "
                             "(.ttf, .otf, or first face of .ttc), loaded before UI startup; "
                             "see the host's --capabilities for compiled drivers")
    parser.add_argument("--font-catalog", default=os.environ.get("GSP_FONT_CATALOG") or None,
                        help="GSPB catalog from gspc font-link, loaded before UI startup")
    for channel in ("api", "backend", "visual"):
        parser.add_argument(f"--{channel}-port", type=port_number,
                            help=f"Loopback {channel} port; 0 allocates a free port" +
                            ("; selects Socket mode" if channel == "backend" else ""))
    parser.add_argument("--input-mode", choices=("shared", "api-exclusive", "browser-exclusive"),
                        help="Input ownership; omitted preserves the simulator default")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--socket-backend", action="store_true",
                        help="Run the isolated executable Backend instead of the default shared library")
    parser.add_argument("--duration", type=float, default=0, help="Backend running time in seconds; 0 runs until interrupted")
    parser.add_argument("--startup-timeout", type=float, default=180,
                        help="Seconds for simulator download/startup (default: 180)")
    parser.add_argument("--scenario", type=Path,
                        help="Run a bounded headless JSON scenario, then exit; optional checks/check labels track acceptance; steps: " + ", ".join(scenario.ACTIONS))
    parser.add_argument("--scenario-schema", action="store_true",
                        help="Print the compact JSON schema and runnable example for --scenario files, then exit")
    parser.add_argument("--report-dir", type=Path,
                        help="Directory for scenario report and PNGs; default: a unique directory in the build tree")
    parser.add_argument("--overwrite-report", action="store_true",
                        help="Reuse a finished scenario report directory containing only its generated files")


def main() -> int:
    if "--scenario-schema" in sys.argv[1:]:
        print(json.dumps(scenario.schema_summary(), indent=2))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    add_run_arguments(parser)
    args = parser.parse_args()
    if bool(args.project) == bool(args.scenes):
        parser.error("specify either --project <dir> (C backend) or --scenes <scene.json...> (direct scene preview)")
    if args.watch and not args.scenes:
        parser.error("--watch requires --scenes")
    if (args.i18n is not None) != (args.locale is not None):
        parser.error("--i18n and --locale must be specified together")
    if args.i18n is not None and not args.scenes:
        parser.error("--i18n requires --scenes")
    if args.duration < 0 or args.startup_timeout <= 0:
        parser.error("duration must be nonnegative and startup-timeout must be positive")
    started = time.monotonic()
    manifest = prepared = None
    cache = None
    try:
        # Share compiled runtime code between --capabilities and launches
        # in this invocation only. Never reuse a cache from the project.
        try:
            cache = tempfile.mkdtemp(prefix="gsp-sim-runtime-")
            args.runtime_cache = os.path.abspath(cache)
        except OSError as error:
            print(f"sim_bridge: runtime cache unavailable: {error}", file=sys.stderr)
        if args.scenes:
            args.dynamic_font = dynamic_font_path(args.dynamic_font)
            args.font_catalog = font_asset_path(args.font_catalog, "Font catalog")
            return run_scene_preview(args)
        # Do this before an often-expensive native build.  host_command()
        # repeats the normalization for callers that use run_backend() directly.
        prepare_scenario(args)
        validate_session(args)
        args.dynamic_font = dynamic_font_path(args.dynamic_font)
        args.font_catalog = font_asset_path(args.font_catalog, "Font catalog")

        def before_build(manifest):
            nonlocal prepared
            prepared = prepare_simulator(args, Path(manifest["component_root"]))

        manifest = build_project(args, before_build=before_build)
        return run_backend(args, manifest, prepared=prepared)
    except KeyboardInterrupt:
        return 130
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        report_scenario_startup_failure(args, exc, started, manifest, prepared)
        parser.exit(1, f"sim_bridge: {exc}\n")
    finally:
        if cache is not None:
            try:
                shutil.rmtree(cache)
            except OSError as error:
                print(f"sim_bridge: could not remove runtime cache: {error}", file=sys.stderr)


if __name__ == "__main__":
    _configure_cli_output()
    raise SystemExit(main())
