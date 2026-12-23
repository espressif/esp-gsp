#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

"""Screen repeated hardware captures for per-case noise and regressions."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from statistics import median

import compare_logs as logs
from aggregate_matrix import cpu_dict, measured_text, sample_sha256

PRESENT = re.compile(
    r"bench: present (?P<name>.+) samples=(?P<samples>\d+) waits=(?P<waits>\d+)"
    r" wait_us=(?P<wait_us>\d+) timeouts=(?P<timeouts>\d+) scanout=(?P<scanout>[01])"
    r" vsyncs=(?P<vsyncs>\d+) supply_misses=(?P<supply_misses>\d+)$")
# Positive limits screen increases, negative limits screen decreases.
LIMITS = {"wall_fps": -3, "cpu_pct": 2, "cpu_us_per_frame": 5, "transition_p95_us": 5}
PACED_LIMITS = {"p95_commit_gap_us": 5, "late_pct": 2}
MIN_REPEATS = 3
WARMUP = "bench: warm-up lap done, measuring"
END = "bench: measurement end"


def capture(path: Path) -> dict:
    blob = path.read_bytes()
    text = logs.clean_log(blob.decode(errors="replace"))
    run = _capture(path, text)
    if blob != path.read_bytes():
        raise ValueError(f"{path}: log changed during validation")
    return dict(run, log_sha256=hashlib.sha256(blob).hexdigest())


def _capture(path: Path, text: str) -> dict:
    run = logs.parse_log_text(path, text)
    config = dict(run.config or ())
    if config.get("protocol") not in {"30", "31", "32"} or not all(config.get(k) for k in
            ("target", "logical", "pixel", "panel", "rotation", "drawbuf", "bundle_crc", "target_hz")):
        raise ValueError(f"{path}: expected a protocol 30, 31 or 32 hardware fingerprint")
    markers = [WARMUP, "bench: ---- summary ----", END]
    if [line for line in text.splitlines() if line in markers] != markers:
        raise ValueError(f"{path}: capture one warm-up and one complete measurement")
    elf, env = run.boot or logs.boot_identity(path, text)
    body = measured_text(text)
    metadata = run.workload or logs.validate_workload(path, body, run.pages, config, logs.case_manifest(30))
    workload = {name: {"id": case.case_id, "category": case.category, "dwell_ms": case.dwell_ms}
                for name, case in metadata.items()}
    present = {}
    for line in body.splitlines():
        if line.startswith("bench: present "):
            m = PRESENT.fullmatch(line)
            if not m or m["name"] in present:
                raise ValueError(f"{path}: invalid or duplicate Presenter record")
            p = {k: int(v) for k, v in m.groupdict().items() if k != "name"}
            if (p["timeouts"] > p["waits"] or p["supply_misses"] > p["vsyncs"]
                    or (not p["scanout"] and p["vsyncs"]) or (not p["waits"] and p["wait_us"])):
                raise ValueError(f"{path}: inconsistent Presenter counters for {m['name']}")
            present[m["name"]] = p
    enabled = config.get("present_metrics", "off")
    expected = list(run.pages) if enabled == "on" else []
    if enabled not in ("off", "on") or list(run.raw_pages) != list(run.pages) or list(present) != expected:
        raise ValueError(f"{path}: incomplete case or Presenter coverage")
    if len({p["scanout"] for p in present.values()}) > 1:
        raise ValueError(f"{path}: inconsistent scanout capability")
    if present:
        env["scanout"] = next(iter(present.values()))["scanout"]

    aggregate = run.cpu_aggregate
    env["cores"] = aggregate.cores
    cases, details = {}, []
    timing = config.get("service_profile") != "off"
    for name, raw in run.raw_pages.items():
        cpu = run.cpu_pages[name]
        details.append(dict(case_id=workload[name]["id"], cpu=cpu_dict(cpu), frames=raw.frames,
                            wall_us=raw.elapsed_us, render_busy_us=raw.busy_us, render_us=raw.render_us,
                            submit_us=raw.submit_us, service_iterations=raw.service_steps if timing else None,
                            service_us=raw.service_us if timing else None, queue_commands=raw.commands if timing else None))
        row = dict(frames=raw.frames, wall_us=raw.elapsed_us,
                   **logs.frame_metrics(cpu, raw.frames, raw.elapsed_us, raw.render_us, raw.submit_us))
        row["core_busy_pct"] = [100 * (cpu.total_us - idle + adjusted) / cpu.total_us
                                for idle, adjusted in zip(cpu.core_idle_us, cpu.core_idle_adjust_us)]
        if name in run.paced:
            row.update(run.paced[name])
            workload[name]["target_hz"] = row["target_hz"]
        elif name in run.work_units:
            row["work_units"] = run.work_units[name]
        if name in run.transitions:
            t = run.transitions[name]
            row.update(transition_count=t.count, transition_frames=t.frames, transition_no_visual=t.no_visual,
                       transition_samples=t.latency_samples, transition_p50_us=t.p50_us,
                       transition_p95_us=t.p95_us, transition_max_us=t.max_us)
        if present:
            row["present"] = present[name]
        cases[name] = row
    cases["aggregate"] = {"frames": run.raw_frames, "wall_us": run.raw_wall_us,
                          "wall_fps": run.throughput(wall=True), "cpu_pct": aggregate.raw_busy_percent,
                          "cpu_us_per_frame": aggregate.busy_us / run.raw_frames}
    if present:
        cases["aggregate"]["present"] = {
            k: sum(p[k] for p in present.values()) for k in next(iter(present.values())) if k != "scanout"}
        cases["aggregate"]["present"]["scanout"] = env["scanout"]
    return {"version": run.version, "elf_prefix": elf,
            "start_us": next(iter(run.cpu_pages.values())).start_us,
            "end_us": next(reversed(run.cpu_pages.values())).end_us,
            "sample_sha256": sample_sha256(details),
            "config": config, "environment": env, "cases": cases,
            "workload": workload}


def continuous(path: Path) -> dict:
    """Validate every measured lap from one boot, without treating laps as independent runs."""
    blob = path.read_bytes()
    text = logs.clean_log(blob.decode(errors="replace"))
    header, warmup, body = text.partition(WARMUP + "\n")
    *parts, tail = re.split(rf"^{END}$", body, flags=re.M)
    if not warmup or not parts or tail.strip() not in ("", "bench: results display begin (excluded from measurement)"):
        raise ValueError(f"{path}: capture one boot through the end of the last complete measurement")
    laps = []
    identity = {}
    for number, part in enumerate(parts, 1):
        if re.findall(r"^bench: measured lap=(\d+) complete$", part, re.M) != [str(number)]:
            raise ValueError(f"{path}: expected measured lap {number}")
        try:
            run = _capture(path, header + warmup + part + END)
        except ValueError as error:
            raise ValueError(f"lap {number}: {error}") from error
        current = {key: run.pop(key) for key in ("version", "elf_prefix", "config", "environment", "workload")}
        if laps and (current != identity or list(run["cases"]) != list(laps[0]["cases"])):
            raise ValueError(f"{path}: configuration or workload changed at lap {number}")
        if laps and run["start_us"] < laps[-1]["end_us"]:
            raise ValueError(f"{path}: overlapping CPU windows at lap {number}")
        identity = current
        laps.append(dict(run, lap=number))
    if blob != path.read_bytes():
        raise ValueError(f"{path}: log changed during validation")
    return dict(identity, log_sha256=hashlib.sha256(blob).hexdigest(), laps=laps,
                span_us=laps[-1]["end_us"] - laps[0]["start_us"],
                measured_us=sum(lap["cases"]["aggregate"]["wall_us"] for lap in laps))


def continuous_table(report: dict) -> str:
    lines = [f"One boot, {len(report['laps'])} measured laps. "
             f"Case windows {report['measured_us']/1e6:.3f} s, elapsed span {report['span_us']/1e6:.3f} s."]
    if report["config"]["protocol"] in {"31", "32"}:
        lines.extend(["", "| Lap | Case windows (s) | Submitted frames | CPU (%) |", "|---:|---:|---:|---:|"])
        for lap in report["laps"]:
            row = lap["cases"]["aggregate"]
            lines.append(f"| {lap['lap']} | {row['wall_us']/1e6:.3f} | {row['frames']} | {row['cpu_pct']:.2f} |")
        return "\n".join(lines)
    lines.extend(["", "| Lap | Submitted frames | FPS | CPU (%) | CPU ms/frame |", "|---:|---:|---:|---:|---:|"])
    for lap in report["laps"]:
        row = lap["cases"]["aggregate"]
        lines.append(f"| {lap['lap']} | {row['frames']} | {row['wall_fps']:.2f} | {row['cpu_pct']:.2f} "
                     f"| {row['cpu_us_per_frame']/1000:.3f} |")
    return "\n".join(lines)


def drawbuf_rows(config: dict) -> int:
    requested = re.fullmatch(r"(0|[1-9]\d*)/([012])/[01]", config["drawbuf"])
    actual = re.fullmatch(r"([1-9]\d*)x([12])", config.get("resolved_drawbuf", ""))
    if not requested or not actual:
        raise ValueError("draw-buffer study requires requested and resolved drawbuf")
    if int(requested[1]) not in (0, int(actual[1])):
        raise ValueError("requested draw-buffer rows were not applied")
    if requested[2] not in ("0", actual[2]):
        raise ValueError("requested draw-buffer count was not applied")
    return int(actual[1])


def missed_target(row: dict) -> bool:
    # Identical integer coordinates need not produce a commit. Keep actual
    # FPS but scale the delivery target, never the number of scheduled slots.
    target = row["target_hz"]
    if "position_changes" in row:
        target *= row["position_changes"] / row["updates"]
    return bool(row["skipped"]) or row["wall_fps"] < .95 * target


def compare(a: list[Path], b: list[Path], *, drawbuf_study: bool = False,
            drawbuf_split: bool = False) -> dict:
    if drawbuf_study and drawbuf_split:
        raise ValueError("choose one draw-buffer experiment")
    study = drawbuf_study or drawbuf_split
    if study and not b:
        raise ValueError("draw-buffer study requires a candidate")
    if not a or (b and len(a) != len(b)):
        raise ValueError("use the same number of captures per build")
    groups, seen = {}, set()
    for label, paths in (("A", a), ("B", b)):
        if not paths:
            continue
        group = groups[label] = []
        for path in paths:
            run = capture(path)
            if groups["A"] and run["config"]["protocol"] != groups["A"][0]["config"]["protocol"]:
                raise ValueError(f"{path}: incompatible protocol")
            if run["sample_sha256"] in seen:
                raise ValueError(f"{path}: duplicate measurement")
            seen.add(run["sample_sha256"])
            if group and run["config"] != group[0]["config"]:
                raise ValueError(f"{path}: mixed configurations in {label}")
            if group and any(run[k] != group[0][k] for k in ("version", "elf_prefix")):
                raise ValueError(f"{path}: mixed firmware in {label}")
            group.append(run)
            first = groups["A"][0]
            for k in ("environment", "config", "workload"):
                if run[k] != first[k]:
                    diff = sorted(key for key in run[k].keys() | first[k].keys() if run[k].get(key) != first[k].get(key))
                    if (study and label == "B" and k == "config"
                            and diff in (["resolved_drawbuf"], ["drawbuf", "resolved_drawbuf"])):
                        continue
                    raise ValueError(f"{path}: incompatible {k}: {', '.join(diff)}")
            if list(run["cases"]) != list(first["cases"]) or any(
                    row.keys() != first["cases"][case].keys() for case, row in run["cases"].items()):
                raise ValueError(f"{path}: incompatible cases, order or metrics")
    if study:
        left, right = first["config"], groups["B"][0]["config"]
        rows = [drawbuf_rows(c) for c in (left, right)]
        counts = [int(c["resolved_drawbuf"].split("x")[1]) for c in (left, right)]
        if rows[0] == rows[1]:
            raise ValueError("draw-buffer study requires different resolved row counts")
        if drawbuf_split:
            if (rows[0] * counts[0] != rows[1] * counts[1]
                    or left["drawbuf"].split("/")[2] != right["drawbuf"].split("/")[2]):
                raise ValueError("split requires equal total rows and memory preference")
        elif (left["drawbuf"].split("/")[1:] != right["drawbuf"].split("/")[1:]
              or counts[0] != counts[1]):
            raise ValueError("draw-buffer count and memory must stay fixed")
    ready = len(a) >= MIN_REPEATS
    unified = first["config"]["protocol"] in {"31", "32"}
    limits = LIMITS | PACED_LIMITS if unified else LIMITS
    results, reviews = {}, []
    for case, row in first["cases"].items():
        # Retain raw lap observations, but never compare mixed update rates.
        if unified and case == "aggregate":
            continue
        summary = results[case] = {}
        different_positions = "position_changes" in row and len({
            r["cases"][case]["position_changes"] for group in groups.values() for r in group
        }) > 1
        if different_positions:
            reviews.append(f"{case}: different position counts; check workload before comparing performance")
        for metric, limit in limits.items():
            if metric not in row:
                continue
            samples = {label: [r["cases"][case][metric] for r in group] for label, group in groups.items()}
            stats = summary[metric] = {key: {"median": median(values), "min": min(values), "max": max(values)}
                                       for key, values in samples.items()}
            base = stats["A"]["median"]
            percentage = metric in ("cpu_pct", "late_pct")
            scale = 1 if percentage else 100 / base if base else None
            stats["unit"] = "pp" if percentage else "%"
            if scale is None:
                stats["status"] = "undefined baseline"
                reviews.append(f"{case}: {metric} undefined baseline")
                continue
            noise = (stats["A"]["max"] - stats["A"]["min"]) * scale
            if len(a) > 1:
                stats["noise"] = noise
            if b and ready:
                stats["delta"] = (stats["B"]["median"] - base) * scale
            if not ready:
                stats["status"] = "insufficient repeats"
            elif different_positions:
                stats["status"] = "different position counts; descriptive only"
            elif noise >= abs(limit):
                stats["status"] = "noisy baseline"
            elif b and (stats["B"]["max"] - stats["B"]["min"]) * scale >= abs(limit):
                stats["status"] = "noisy candidate"
            elif b and stats["delta"] / limit >= 1:
                stats["status"] = "review"
            elif b and abs(stats["delta"]) <= noise:
                stats["status"] = "within noise"
            else:
                stats["status"] = "below alert threshold"
            if stats["status"] in ("review", "noisy baseline", "noisy candidate"):
                reviews.append(f"{case}: {metric} {stats['status']}")
        if "present" in row and case != "aggregate":
            for label, group in groups.items():
                timeouts = sum(r["cases"][case]["present"]["timeouts"] for r in group)
                if timeouts:
                    reviews.append(f"{case}: {label} Presenter timeouts={timeouts}")
        if "target_hz" in row:
            for label, group in groups.items():
                if any(missed_target(r["cases"][case]) for r in group):
                    reviews.append(f"{case}: {label} missed target or skipped updates; not matched-rate CPU evidence")
    return {"schema": "gsp-repeat-screen-v1", "drawbuf_study": drawbuf_study,
            "drawbuf_split": drawbuf_split, "groups": groups, "thresholds": limits,
            "sufficient_repeats": ready, "metrics": results, "review": reviews}


def readable(report: dict) -> str:
    groups = report["groups"]
    config = groups["A"][0]["config"]
    labels = " / ".join(f"{label} {runs[0]['elf_prefix']} × {len(runs)}" for label, runs in groups.items())
    unified = config["protocol"] in {"31", "32"}
    lines = [f"Protocol {config['protocol']} | {config['target']} {config['logical']} {config['pixel']} "
             f"{config['pressure']} | {labels}", "",
             "Submitted wall FPS and all-core CPU. Transition P95 uses at most 16 completions per run."]
    if unified:
        lines.append("Paced cases use native repaint. Late = Presenter commit gap > 1.5 target periods, not scanout.")
    if report.get("drawbuf_split"):
        tiles = [group[0]["config"]["resolved_drawbuf"] for group in groups.values()]
        lines.append(f"Draw-buffer split ({tiles[0]} → {tiles[1]}). Equal total rows. Check peak memory separately.")
    if report.get("drawbuf_study"):
        rows = [drawbuf_rows(group[0]["config"]) for group in groups.values()]
        lines.append(f"Draw-buffer study ({rows[0]} → {rows[1]} rows). Memory budgets differ.")
    for label, group in groups.items():
        if unified:
            continue
        cost = median(r["cases"]["aggregate"]["cpu_us_per_frame"] for r in group)
        lines.append(f"- {label} median CPU time per submitted frame (all cores): {cost / 1000:.3f} ms")
        if "present" in group[0]["cases"]["aggregate"]:
            totals = [r["cases"]["aggregate"]["present"] for r in group]
            counts = {k: sum(t[k] for t in totals) for k in totals[0]}
            scan = (f", {counts['supply_misses']} supply misses in {counts['vsyncs']} VSYNCs"
                    if totals[0]["scanout"] else "")
            lines.append(f"- {label} Presenter (all runs): "
                         f"{counts['samples']} commits, {counts['waits']} waits, "
                         f"{counts['wait_us']} µs waiting, {counts['timeouts']} timeouts{scan}.")
    lines.extend(["", "| Case | Metric | A median | A spread | B median | Change | Screen |",
                  "|---|---|---:|---:|---:|---:|---|"])
    for case in sorted(report["metrics"], key=lambda k: k != "aggregate"):
        hz = groups["A"][0]["cases"][case].get("target_hz")
        title = f"{case} ({hz} Hz)" if hz else case
        for metric, stats in report["metrics"][case].items():
            noise = f"{stats['noise']:.2f}{stats['unit']}" if "noise" in stats else "—"
            delta = f"{stats['delta']:+.2f}{stats['unit']}" if "delta" in stats else "—"
            b = f"{stats['B']['median']:.2f}" if "B" in stats else "—"
            lines.append(f"| {title} | {metric} | {stats['A']['median']:.2f} | {noise} | {b} | {delta} | {stats['status']} |")
    lines.extend(logs.cadence_table({label: [run["cases"] for run in group] for label, group in groups.items()}))
    transitions = [name for name, row in groups["A"][0]["cases"].items() if "transition_count" in row]
    if transitions:
        lines.extend(["", "Transition totals across runs. P95 includes all completions in the sample window."])
        if "drag cancel" in transitions:
            lines.append(logs.cancel_note(config))
        lines.extend(["",
                      "| Case | Group | Completions | No visual | Transition frames | Frames/completion | Latency samples |",
                      "|---|---|---:|---:|---:|---:|---:|"])
        for case in transitions:
            for label, group in groups.items():
                rows = [run["cases"][case] for run in group]
                count = sum(row["transition_count"] for row in rows)
                no_visual = sum(row["transition_no_visual"] for row in rows)
                frames = sum(row["transition_frames"] for row in rows)
                samples = sum(row["transition_samples"] for row in rows)
                lines.append(f"| {case} | {label} | {count} | {no_visual} | {frames} | {frames / count:.2f} | {samples} |")
    return "\n".join(lines + [""] + [f"- {item}" for item in report["review"]])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--baseline", type=Path, nargs="+")
    inputs.add_argument("--continuous", type=Path, help="validate all measured laps of one uninterrupted boot")
    parser.add_argument("--candidate", type=Path, nargs="+", default=[])
    parser.add_argument("--json", type=Path, help="write machine-readable evidence and results")
    buffers = parser.add_mutually_exclusive_group()
    buffers.add_argument("--drawbuf-study", action="store_true",
                         help="compare different draw-buffer row counts with all other settings fixed")
    buffers.add_argument("--drawbuf-split", action="store_true",
                         help="compare one and two buffers with equal total rows and memory preference")
    parser.add_argument("--fail-on-review", action="store_true")
    args = parser.parse_args()
    if args.continuous and (args.candidate or args.drawbuf_study or args.drawbuf_split or args.fail_on_review):
        parser.error("--continuous only accepts --json")
    paths = [args.continuous] if args.continuous else args.baseline + args.candidate
    try:
        report = (continuous(args.continuous) if args.continuous else
                  compare(args.baseline, args.candidate, drawbuf_study=args.drawbuf_study,
                          drawbuf_split=args.drawbuf_split))
        if args.json:
            if args.json.exists() and any(p.samefile(args.json) for p in paths):
                parser.error("refusing to overwrite an input log")
            args.json.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(continuous_table(report) if args.continuous else readable(report))
    if args.fail_on_review and (report["review"] or not report["sufficient_repeats"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
