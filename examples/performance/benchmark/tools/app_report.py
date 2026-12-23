#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
"""Validate a protocol 31 or 32 benchmark and export one CSV row per measured case."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re
import sys

import compare_logs

SAMPLE = re.compile("apps:" + compare_logs.PACED_FIELDS)
CADENCE_COLUMNS = ("unchanged", "slot_execution_pct", "position_changes", "commits_per_change_pct",
                   "commits_exceed_changes", "p50_commit_gap_us", "p95_minus_p50_us",
                   "max_late_run", "max_skip_run")


def row(config, title, case, cpu, frames, wall, render, submit, paced):
    return dict(protocol=config["protocol"], case=case.case_id, title=title, category=case.category,
                dwell_ms=case.dwell_ms, target_hz=case.target_hz, frames=frames, wall_us=wall,
                start_us=cpu.start_us, end_us=cpu.end_us,
                **compare_logs.frame_metrics(cpu, frames, wall, render, submit),
                cpu_busy_us=cpu.busy_us, cpu_cores=cpu.cores, cpu_idle_adjust_us=cpu.idle_adjust_us,
                target=config["target"], logical=config["logical"], pixel=config["pixel"],
                bundle_crc=config["bundle_crc"], lvgl_category=case.lvgl_category, ew_category=case.ew_category,
                **{k: paced.get(k) for k in ("updates", "skipped", "commits", "late", "late_pct",
                                              "p95_commit_gap_us", "max_commit_gap_us")})


def export_rows(run: compare_logs.Run) -> list[dict]:
    config = dict(run.config or ())
    if config.get("protocol") not in {"31", "32"} or config.get("run_mode", "full") != "full":
        raise ValueError("expected a complete protocol 31 or 32 hardware run")
    rows = []
    for title, case in run.workload.items():
        raw = run.raw_pages[title]
        transition = run.transitions.get(title)
        item = row(config, title, case, run.cpu_pages[title], raw.frames, raw.elapsed_us,
                   raw.render_us, raw.submit_us, run.paced.get(title, {}))
        mode = "native" if case.target_hz else "transition" if transition else config["pressure"]
        item.update(pressure=config["pressure"], pressure_mode=mode, active_fps=run.throughput(title),
                    render_busy_us=raw.busy_us, render_us=raw.render_us, submit_us=raw.submit_us,
                    work_units=run.work_units.get(title),
                    transition_p95_us=transition.p95_us if transition else None)
        if config["protocol"] == "32":
            paced = run.paced.get(title, {})
            item.update({key: paced.get(key) for key in CADENCE_COLUMNS})
            item.update(cancel_timing=config["cancel_timing"] if case.case_id == "DRAG_CANCEL" else None,
                        transition_count=transition.count if transition else None,
                        transition_frames=transition.frames if transition else None,
                        transition_no_visual=transition.no_visual if transition else None)
        rows.append(item)
    return rows


def parse(text: str, path: Path) -> list[dict]:
    """Read unified captures or audit the old standalone applications=v1 records."""
    text = compare_logs.clean_log(text)
    if "apps: begin" not in text:
        return export_rows(compare_logs.parse_log_text(path, text))
    # The old playback order differs from the interleaved protocol 31 order.
    cases = {case.case_id: (title, case) for title, case in compare_logs.case_manifest(31).items()
             if case.target_hz}
    configs = re.findall(r"^bench: config (protocol=.*)$", text, re.M)
    start = f"apps: begin cases={len(cases)} warm_us=750000 sample_s=3 pressure=native"
    if (len(configs) != 1 or text.count("apps: begin") != 1 or
            len(re.findall("^apps: end$", text, re.M)) != 1):
        raise ValueError("expected one boot and a complete application suite")
    config = dict(word.split("=", 1) for word in configs[0].split() if "=" in word)
    cores = int(config.get("cpu_cores", 0))
    tick = int(config.get("cpu_tick_hz", 0))
    if (compare_logs.CADENCE_MARKER.search(text) or compare_logs.CADENCE_CONFIG.keys() & config.keys() or
            cores not in (1, 2) or not 0 < tick <= 1_000_000 or
            config.get("cpu_tolerance_us") != str((1_000_000 + tick - 1) // tick) or
            config.get("cpu") != "freertos_idle_v2" or config.get("cpu_clock") != "esp_timer" or
            config.get("cpu_bits") != "64" or config.get("protocol") != "30" or
            config.get("applications") != "v1" or config.get("touch") != "disabled" or
            config.get("cpu_adjust") != "per_core_tick_clamp_v1" or
            not all(config.get(k) for k in ("bundle_crc", "target", "logical", "pixel"))):
        raise ValueError("unsupported hardware or CPU fingerprint")
    prefix, _, _ = text.partition("apps: end")
    if compare_logs.INVALID_RUNTIME_RE.search(prefix):
        raise ValueError("runtime or physical input error during application run")
    lines = prefix.splitlines()
    records = [line for line in lines[lines.index(start)+1:]
               if line.startswith(("apps:", "bench: cpu["))]
    if len(records) != 2 * len(cases):
        raise ValueError("missing or extra application samples")
    previous_end = 0
    rows = []
    for i in range(0, len(records), 2):
        match = SAMPLE.fullmatch(records[i])
        cpu = compare_logs.CPU_RE.fullmatch(records[i+1])
        if not match or not cpu or match[1] not in cases or cpu["name"] != match[1]:
            raise ValueError("invalid or duplicate historical application sample")
        title, case = cases.pop(match[1])
        paced = compare_logs.paced_metrics(match, case)
        sample = compare_logs.parse_cpu_fields(cpu["fields"], path, cores, aggregate=False,
                                               tolerance_us=int(config["cpu_tolerance_us"]))
        if sample.window_us != paced["wall_us"] or sample.start_us < previous_end:
            raise ValueError(f"{title}: inconsistent counters or timestamps")
        previous_end = sample.end_us
        rows.append(row(config, title, case, sample, paced["frames"], paced["wall_us"],
                        paced["render_us"], paced["submit_us"], paced))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    try:
        rows = export_rows(compare_logs.parse_log(args.log))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
