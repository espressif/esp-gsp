#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

"""Compare the final measured benchmark summary from IDF monitor logs."""

from __future__ import annotations

import argparse
import dataclasses
import re
import struct
from pathlib import Path
from statistics import median
from vector_cases import VECTOR_CASES, expected_commands


ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
VERSION_RE = re.compile(r"app_init: App version:\s+(\S+)")
CONFIG_RE = re.compile(r"^bench: config\s+(?P<values>.+)$")
RUN_RE = re.compile(
    r"^bench: run mode=(?P<mode>[a-z]+)"
    r"(?: cases=\d+| case=(?P<case>\S+).* dwell_ms=(?P<dwell>\d+))?$"
)
CASE_RE = re.compile(r"bench: case id=(\w+) category=(\w+) dwell_ms=(\d+)")
PACED_FIELDS = (
    r" case=(\w+) target_hz=(\d+) frames=(\d+) wall_us=(\d+)"
    r" render_us=(\d+) submit_us=(\d+) updates=(\d+) skipped=(\d+)"
    r" commits=(\d+) late=(\d+) p95_gap_us=(\d+) max_gap_us=(\d+) errors=0 render_errors=0 valid=1")
PACED_RE = re.compile("bench: paced" + PACED_FIELDS)
CADENCE_MARKER = re.compile(r"bench:[ \t]*cadence")
CADENCE_RE = re.compile(
    r"bench: cadence case=(\w+) unchanged=(\d+) p50_gap_us=(\d+) max_late_run=(\d+) max_skip_run=(\d+)", re.ASCII)
POSITION_CASES = {"CACHED", "SCROLL", "READER", "CARDS", "OPACITY"}
CADENCE_CONFIG = {"cancel_timing": "visual_end", "cadence": "v1"}
# Separate firmware counters must agree with the case-specific work units.
ACTIVITY_RE = {
    "P_QOI": re.compile(r"bench: dynamic qoi accepted=(\d+) errors=0"),
    "P_SCALE": re.compile(r"bench: image scale updates=(\d+) commands=(\d+) errors=0"),
    "P_CLOCK": re.compile(r"bench: clock period_ms=\d+ target_hz=[\d.]+ updates=(\d+) commands=(\d+) errors=0"),
}
PRESSURE_RE = re.compile(
    r"^bench: pressure\[(?P<name>.+)\] mode=(?P<mode>full|native|transition)"
    r" period_ms=(?P<period>\d+) ticks=(?P<ticks>\d+)"
    r" requests=(?P<requests>\d+) accepted=(?P<accepted>\d+)"
    r" rejected=(?P<rejected>\d+) errors=(?P<errors>\d+)$"
)
RESOLVED_CONFIG_RE = re.compile(
    r"(?:^|\s)present_target: target:\s+(?P<values>.+)$"
)
INVALID_RUNTIME_RE = re.compile(
    r"(?:lcd\.rgb: LCD underrun|spi_master: DMA TX underflow|Guru Meditation Error|"
    r"Task watchdog got triggered|Interrupt wdt timeout|"
    r"(?i:stack overflow in task|stack protection fault|stack canary watchpoint triggered)|"
    r"bench: physical input detected|bench: unexpected scene change|"
    r"bench: page visibility mismatch|"
    r"gsp_update: Unknown bind ID|Display render failed:|"
    r"gsp_renderer: Glyph run failed:|gsp_frame_loop: render area \d+ failed:|"
    r"assert failed:|abort\(\) was called|"
    r"gsp_repeater: Repeater slots insufficient|"
    r"gsp_repeater: Repeater window exceeds slots|"
    r"gsp_repeater: Row instance create failed|"
    r"esp_gsp: list \d+: repeater init failed|"
    r"esp_gsp: list \d+: initial reconcile failed)"
)
ROW_RE = re.compile(
    r"^bench:\s+(?P<name>.+?)\s+"
    r"(?P<wall>\d+\.\d+)\s+(?P<busy>\d+\.\d+)\s+"
    r"(?P<render>\d+\.\d+)\s+(?P<submit>\d+\.\d+)\s+"
    r"(?:(?P<service>\d+\.\d+)\s+(?P<commands>\d+\.\d+)\s+)?"
    r"(?P<seconds>\d+)\s*$"
)
AGGREGATE_ACTIVE_RE = re.compile(
    r"^bench: aggregate active throughput\s+(?P<fps>\d+\.\d+) fps"
)
HISTORICAL_AGGREGATE_BUSY_RE = re.compile(
    r"^bench: aggregate busy throughput\s+(?P<fps>\d+\.\d+) fps"
)
AGGREGATE_WALL_RE = re.compile(
    r"^bench: aggregate wall throughput\s+(?P<fps>\d+\.\d+) fps"
)
AGGREGATE_RAW_RE = re.compile(
    r"^bench: aggregate raw frames=(?P<frames>\d+)"
    r"\s+wall_us=(?P<wall_us>\d+)\s+busy_us=(?P<busy_us>\d+)"
    r"(?:\s+(?:render_busy_ratio|utilization)=(?P<ratio>\d+\.\d+)%)?"
)
LEGACY_RE = re.compile(
    r"^bench: legacy dwell-weighted busy score\s+"
    r"(?P<fps>\d+\.\d+) fps"
)
HISTORICAL_WEIGHTED_RE = re.compile(
    r"^bench: weighted average\s+(?P<fps>\d+\.\d+) busy fps"
)
TRANSITION_RE = re.compile(
    r"^bench: transition\[(?P<name>.+)\]"
    r"\s+count=(?P<count>\d+)\s+errors=(?P<errors>\d+)"
    r"\s+no_visual=(?P<no_visual>\d+)\s+frames=(?P<frames>\d+)"
    r"\s+frames_avg=(?P<frames_avg>\d+\.\d+)"
    r"\s+latency_avg=(?P<latency_avg>\d+\.\d+)us"
    r"\s+p50=(?P<p50>\d+)us\s+p95=(?P<p95>\d+)us"
    r"\s+max=(?P<maximum>\d+)us"
    r"\s+snapshot=(?P<snapshot>\d+)\s+direct=(?P<direct>\d+)"
    r"\s+inplace=(?P<inplace>\d+)\s+streamed=(?P<streamed>\d+)"
    r"\s+path_failures=(?P<path_failures>\d+)"
    r"(?: latency_window=latest samples=(?P<samples>\d+))?$"
)
DRAWER_RE = re.compile(
    r"^bench: drawer opens=(?P<opens>\d+)"
    r"\s+closes=(?P<closes>\d+)\s+errors=(?P<errors>\d+)$"
)
PAGE_FLOW_RE = re.compile(
    r"^bench: page_flow completed=(?P<completed>\d+)"
    r" pages_mask=(?P<pages_mask>\d+) errors=(?P<errors>\d+)$"
)
DETAIL_RE = re.compile(
    r"^bench: detail\[(?P<name>.+)\]"
    r"\s+frames=(?P<frames>\d+)\s+elapsed_us=(?P<elapsed>\d+)"
    r"\s+busy_us=(?P<busy>\d+)\s+render_us=(?P<render>\d+)"
    r"\s+submit_us=(?P<submit>\d+)\s+service_steps=(?P<steps>\d+)"
    r"\s+service_us=(?P<service>\d+)\s+commands=(?P<commands>\d+)"
)
UI_RE = re.compile(r"^bench: ui\[(?P<name>.+)\] steps=(?P<steps>\d+) step_us=(?P<step_us>\d+)$")
VIEWPORT_RE = re.compile(
    r"^bench: viewport\[(?P<name>.+)\] attempts=(?P<attempts>\d+) started=(?P<started>\d+)"
    r" reused=(?P<reused>\d+) skipped=(?P<skipped>\d+) active=(?P<active>[01])"
    r" reason=(?P<reason>\d+) error=(?P<error>-?\d+)$")
AGGREGATE_UI_RE = re.compile(r"^bench: aggregate ui step_us=(?P<step_us>\d+)$")
CPU_RE = re.compile(r"^bench: cpu\[(?P<name>.+)\](?P<fields>.*)$")
CPU_FIELDS_RE = re.compile(
    r" valid=(?P<valid>[01]) busy_bp=(?P<busy_bp>-?\d+)"
    r" cores=(?P<cores>\d+) windows=(?P<windows>\d+)"
    r" window_us=(?P<window_us>\d+) total_us=(?P<total_us>\d+)"
    r" idle_us=(?P<idle_us>\d+) core_idle_us=(?P<core_idle_us>\d+(?:,\d+)*)"
    r"(?: tolerance_us=(?P<tolerance_us>\d+) idle_adjust_us=(?P<idle_adjust_us>\d+)"
    r" core_idle_adjust_us=(?P<core_idle_adjust_us>\d+(?:,\d+)*))?"
    r" snapshot_us=(?P<snapshot_us>\d+)"
    r"(?: start_us=(?P<start_us>\d+) end_us=(?P<end_us>\d+))?$"
)
ERROR_COUNTER_RE = re.compile(
    r"^bench: (?:components commands=\d+|dynamic qoi accepted=\d+|"
    r"image scale updates=\d+ commands=\d+|"
    r"static_move .* commands=\d+|move .* commands=\d+|"
    r"clock .* updates=\d+ commands=\d+)"
    r".*errors=(?P<errors>\d+)"
)
ROTATION_RESULT_RE = re.compile(
    r"^bench: image rotation updates=(?P<updates>\d+)"
    r"\s+commands=(?P<commands>\d+)\s+errors=(?P<errors>\d+)$"
)
VECTOR_RESULT_RE = re.compile(
    r"^bench: vector\[(?P<name>vector resize|vector rotation|vector tint|vector morph|vector move|vector fit|vector paints|vector eyes)\]"
    r" updates=(?P<updates>\d+) commands=(?P<commands>\d+) errors=(?P<errors>\d+)$"
)
STORM_RESULT_RE = re.compile(
    r"^bench: storm period_ms=(?P<period>\d+)"
    r"\s+target_hz=(?P<hz>\d+\.\d+)\s+updates=(?P<updates>\d+)"
    r"\s+commands=(?P<commands>\d+)\s+rejected=(?P<rejected>\d+)"
    r"(?: errors=(?P<errors>\d+))?$"
)
WHEEL_ERROR_RE = re.compile(
    r"^bench: wheel command_errors=(?P<errors>\d+)$"
)
KEYBOARD_RE = re.compile(
    r'^bench: keyboard presses=(?P<presses>\d+)'
    r'(?:\s+completed=(?P<completed>\d+))?'
    r'\s+text_updates=(?P<updates>\d+)\s+backspaces=(?P<backspaces>\d+)'
    r'(?:\s+overflows=(?P<overflows>\d+)'
    r'\s+mismatches=(?P<mismatches>\d+)\s+errors=(?P<errors>\d+)'
    r'\s+capacity=(?P<capacity>\d+))?'
    r'\s+final="(?P<final>[^"]*)"'
    r'(?:\s+expected="(?P<expected>[^"]*)")?$'
)
GRID_RE = re.compile(
    r"^bench: grid binds=(?P<binds>\d+)"
    r"\s+drags=(?P<drags>\d+)\s+errors=(?P<errors>\d+)$"
)
CAPACITY_RE = re.compile(
    r"^bench: capacity\[(?P<name>.+)\] objects=(?P<objects>\d+)"
    r" box=(?P<w>\d+)x(?P<h>\d+) alpha=(?P<alpha>\d+)$")
DROPDOWN_RE = re.compile(r"^bench: dropdown selections=(\d+) errors=(\d+)$")


@dataclasses.dataclass(frozen=True)
class Case:
    case_id: str
    category: str
    dwell_ms: int | None
    target_hz: int | None = None
    lvgl_category: str = ""
    ew_category: str = ""


def case_manifest(protocol: int) -> dict[str, Case]:
    """Read the firmware's ordered workload, including retired pages only for old logs."""
    path = Path(__file__).resolve().parents[1] / "main/bench_cases.inc"
    cases = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        app = re.fullmatch(r'APP\((\w+),\s*"([^"]+)",\s*(\d+),\s*"([^"]*)",\s*"([^"]*)"\)', line)
        page = re.fullmatch(r'(BENCH_CASE|RETIRED)\((\w+),\s*\w+,\s*"([^"]+)",\s*"([^"]+)",\s*(\w+)\)', line)
        if app and protocol >= 31:
            key, name, hz, lv, ew = app.groups()
            case = Case(key, "paced", 3000, int(hz), lv, ew)
        elif page and (page[1] == "BENCH_CASE" or protocol <= 30):
            _, key, name, category, dwell = page.groups()
            # Composite and drawer durations are firmware macros.
            ms = dwell.rstrip("U")
            case = Case(key, category, int(ms) if ms.isdecimal() else None)
        else:
            continue
        if name in cases:
            raise ValueError(f"{path}: duplicate case title {name!r}")
        cases[name] = case
    if (len(cases) != (68 if protocol >= 31 else 58) or
            len({case.case_id for case in cases.values()}) != len(cases) or
            sum(case.target_hz is not None for case in cases.values()) != (23 if protocol >= 31 else 0)):
        raise ValueError(f"{path}: incomplete or duplicate case manifest")
    return cases


def paced_metrics(match: re.Match, case: Case) -> dict:
    """Check the same frame, update and commit invariants for both log formats."""
    hz, frames, wall, render, submit, updates, skipped, commits, late, p95, maximum = map(int, match.groups()[1:])
    if match[1] != case.case_id or hz != case.target_hz:
        raise ValueError(f"{case.case_id}: invalid paced case or target")
    # N-1 commit intervals, each strictly late only beyond 1.5 periods.
    budget = 1_500_000 // hz
    gaps = frames - 1
    above_rank = gaps // 20  # nearest-rank P95; with fewer than 20 gaps P95 is max
    # The maximum, and at least above_rank other intervals >= P95, must
    # fit inside the same wall window. No invented interval before commit 1.
    minimum_span = maximum + above_rank * p95 + gaps - above_rank - 1
    if (frames != commits or not 2 <= frames <= updates or wall < 3_000_000 or render + submit > wall or
            updates + skipped != 3 * hz or not 0 < p95 <= maximum <= wall or
            minimum_span > wall or (not above_rank and p95 != maximum) or
            late > gaps or maximum + max(0, late - 1) * (budget + 1) > wall or
            bool(late) != (maximum > budget) or (p95 > budget) != (late > above_rank)):
        raise ValueError(f"{case.case_id}: inconsistent paced counters or timestamps")
    return dict(target_hz=hz, frames=frames, wall_us=wall, render_us=render, submit_us=submit,
                updates=updates, skipped=skipped, commits=commits, late=late,
                late_pct=100 * late / (commits - 1), p95_commit_gap_us=p95, max_commit_gap_us=maximum)


def cadence_metrics(line: str, case_id: str, paced: dict) -> dict:
    match = CADENCE_RE.fullmatch(line)
    if not match or match[1] != case_id:
        raise ValueError(f"{case_id}: missing, malformed or misplaced cadence record")
    unchanged, p50, late_run, skip_run = map(int, match.groups()[1:])
    updates, skipped = paced["updates"], paced["skipped"]
    gaps, late = paced["commits"] - 1, paced["late"]
    p95, maximum = paced["p95_commit_gap_us"], paced["max_commit_gap_us"]
    budget = 1_500_000 // paced["target_hz"]
    # In sorted order, the last `late` gaps must exceed the budget. The
    # nearest-rank values and maximum also bound the minimum total gap time.
    minimum_span = sum(max(1, budget + 1 if i > gaps - late else 0,
                           p50 if i >= (gaps + 1) // 2 else 0, p95 if i >= gaps - gaps // 20 else 0,
                           maximum if i == gaps else 0)
                       for i in range(1, gaps + 1))
    # At most one run on each side of every separator, including both ends.
    if (not 0 < p50 <= p95 or (gaps == 1 and p50 != maximum) or
            (p50 > budget) != (late > gaps // 2) or minimum_span > paced["wall_us"] or
            not late_run <= late <= late_run * (gaps - late + 1) or
            not skip_run <= skipped <= skip_run * (updates + 1) or
            unchanged >= updates or (unchanged and case_id not in POSITION_CASES)):
        raise ValueError(f"{case_id}: inconsistent cadence counters or timestamps")
    result = dict(unchanged=unchanged, slot_execution_pct=100 * updates / (updates + skipped),
                  p50_commit_gap_us=p50, p95_minus_p50_us=p95 - p50,
                  max_late_run=late_run, max_skip_run=skip_run)
    if case_id in POSITION_CASES:
        changes = updates - unchanged
        result.update(position_changes=changes, commits_per_change_pct=100 * paced["commits"] / changes,
                      commits_exceed_changes=paced["commits"] > changes)
    return result


@dataclasses.dataclass(frozen=True)
class Page:
    wall_fps: float
    busy_fps: float
    render_ms: float
    submit_ms: float
    service_us: float | None
    commands_s: float | None
    seconds: int


@dataclasses.dataclass(frozen=True)
class RawPage:
    frames: int
    elapsed_us: int
    busy_us: int
    render_us: int
    submit_us: int
    service_steps: int
    service_us: int
    commands: int


@dataclasses.dataclass(frozen=True)
class UiPage:
    steps: int
    step_us: int


@dataclasses.dataclass(frozen=True)
class CpuSample:
    """Whole-system non-idle runtime, normalized over all configured cores.

    total_us is one ESP_TIMER delta; available core time is total_us * cores.
    Aggregate samples sum disjoint windows, rather than averaging percentages.
    """

    valid: bool
    busy_bp: int
    cores: int
    windows: int
    window_us: int
    total_us: int
    idle_us: int
    core_idle_us: tuple[int, ...]
    snapshot_us: int
    start_us: int | None = None
    end_us: int | None = None
    tolerance_us: int = 0
    idle_adjust_us: int = 0
    core_idle_adjust_us: tuple[int, ...] = ()

    @property
    def busy_percent(self) -> float:
        return self.busy_bp / 100.0

    @property
    def idle_used_us(self) -> int:
        return self.idle_us - self.idle_adjust_us

    @property
    def busy_us(self) -> int:
        return self.total_us * self.cores - self.idle_used_us

    @property
    def raw_busy_percent(self) -> float:
        return 100 * self.busy_us / (self.total_us * self.cores)

    @property
    def busy_adjustment_percentage_points(self) -> float:
        return 100.0 * self.idle_adjust_us / (self.total_us * self.cores)


@dataclasses.dataclass(frozen=True)
class Transition:
    count: int
    errors: int
    no_visual: int
    frames: int
    frames_avg: float
    latency_avg_us: float
    p50_us: int
    p95_us: int
    max_us: int
    snapshot: int
    direct: int
    inplace: int
    streamed: int
    path_failures: int
    latency_samples: int | None


@dataclasses.dataclass(frozen=True)
class Run:
    version: str
    score_fps: float
    metric: str
    wall_fps: float | None
    legacy_fps: float | None
    pages: dict[str, Page]
    transitions: dict[str, Transition]
    config: tuple[tuple[str, str], ...] | None
    raw_frames: int | None
    raw_wall_us: int | None
    raw_busy_us: int | None
    ui_pages: dict[str, UiPage] = dataclasses.field(default_factory=dict)
    raw_ui_step_us: int | None = None
    viewport_pages: dict[str, dict[str, int]] = dataclasses.field(default_factory=dict)
    cpu_pages: dict[str, CpuSample] = dataclasses.field(default_factory=dict)
    cpu_aggregate: CpuSample | None = None
    raw_pages: dict[str, RawPage] = dataclasses.field(default_factory=dict)
    workload: dict[str, Case] = dataclasses.field(default_factory=dict)
    paced: dict[str, dict] = dataclasses.field(default_factory=dict)
    work_units: dict[str, int] = dataclasses.field(default_factory=dict)
    boot: tuple[str, dict] | None = None

    @property
    def weighted_fps(self) -> float:
        """Compatibility accessor for callers consuming historical logs."""
        return self.score_fps

    def throughput(self, name: str | None = None, *, wall: bool = False) -> float | None:
        """Use raw counters for deltas; keep firmware-rounded values for display."""
        if name is not None:
            if name in self.raw_pages:
                raw = self.raw_pages[name]
                return raw.frames * 1e6 / (raw.elapsed_us if wall else raw.busy_us)
            page = self.pages[name]
            return page.wall_fps if wall else page.busy_fps
        duration = self.raw_wall_us if wall else self.raw_busy_us
        if self.raw_frames is not None and duration:
            return self.raw_frames * 1e6 / duration
        return self.wall_fps if wall else self.score_fps


def frame_metrics(cpu: CpuSample, frames: int, wall: int, render: int, submit: int) -> dict:
    """Shared unrounded values for CSV and repeat comparisons."""
    return dict(wall_fps=frames * 1e6 / wall,
                cpu_pct=cpu.raw_busy_percent, cpu_us_per_frame=cpu.busy_us / frames,
                render_us_per_frame=render / frames, submit_us_per_frame=submit / frames)


def parse_cpu_fields(fields: str, path: Path, cores: int, *, aggregate: bool,
                     tolerance_us: int | None = None) -> CpuSample:
    match = CPU_FIELDS_RE.fullmatch(fields)
    if match is None:
        raise ValueError(f"{path}: malformed CPU record")
    values = match.groupdict()
    core_idle = tuple(map(int, values.pop("core_idle_us").split(",")))
    adjustment_fields = {key: values.pop(key) for key in
                         ("tolerance_us", "idle_adjust_us", "core_idle_adjust_us")}
    adjusted = adjustment_fields["tolerance_us"] is not None
    if adjusted != (tolerance_us is not None):
        raise ValueError(f"{path}: missing or unexpected CPU endpoint adjustment fields")
    core_adjust = tuple(map(int, adjustment_fields["core_idle_adjust_us"].split(","))) if adjusted else (0,) * cores
    sample = CpuSample(valid=bool(int(values.pop("valid"))), core_idle_us=core_idle,
                       tolerance_us=int(adjustment_fields["tolerance_us"]) if adjusted else 0,
                       idle_adjust_us=int(adjustment_fields["idle_adjust_us"]) if adjusted else 0,
                       core_idle_adjust_us=core_adjust, **{
        key: (int(value) if value is not None else None)
        for key, value in values.items()
    })
    if not sample.valid or not 0 <= sample.busy_bp <= 10000:
        raise ValueError(f"{path}: unavailable or invalid CPU sample")
    if sample.cores != cores or len(core_idle) != cores or len(core_adjust) != cores or sample.windows < 1:
        raise ValueError(f"{path}: CPU core/window count mismatch")
    if adjusted and sample.tolerance_us != tolerance_us:
        raise ValueError(f"{path}: CPU endpoint tolerance does not match configuration")
    if not 0 < sample.total_us <= ((1 << 64) - 1) // (cores * 10000) or \
            sample.total_us != sample.window_us or \
            sample.snapshot_us > sample.window_us or \
            sum(core_idle) != sample.idle_us or sum(core_adjust) != sample.idle_adjust_us or \
            any(adjust > raw or raw - adjust > sample.total_us or
                adjust > sample.tolerance_us * sample.windows
                for raw, adjust in zip(core_idle, core_adjust)):
        raise ValueError(f"{path}: invalid CPU runtime counters")
    if not aggregate and core_adjust != tuple(max(raw - sample.total_us, 0) for raw in core_idle):
        raise ValueError(f"{path}: CPU adjustment must equal the raw per-core endpoint excess")
    capacity = sample.total_us * cores
    if sample.busy_bp != (capacity - sample.idle_used_us) * 10000 // capacity:
        raise ValueError(f"{path}: CPU utilization does not match raw counters")
    if aggregate:
        if sample.start_us is not None or sample.end_us is not None:
            raise ValueError(f"{path}: aggregate CPU record has case endpoints")
    elif sample.windows != 1 or sample.start_us is None or sample.end_us is None or \
            sample.start_us <= 0 or not sample.start_us < sample.end_us < (1 << 64) or \
            sample.end_us - sample.start_us != sample.total_us:
        raise ValueError(f"{path}: invalid CPU window endpoints")
    return sample


def validate_cpu_records(path: Path, cpu_records: list[str], aggregate_cpu_records: list[str],
                         config_map: dict[str, str], raw_pages: dict[str, RawPage],
                         raw_wall_us: int | None) -> tuple[dict[str, CpuSample], CpuSample]:
    cpu_pages: dict[str, CpuSample] = {}
    adjusted = int(config_map.get("protocol", "29")) >= 30
    required_cpu = {"cpu": "freertos_idle_v2" if adjusted else "freertos_idle_v1", "cpu_clock": "esp_timer",
                    "cpu_bits": "64", "cpu_tasks": "64", "cpu_scope": "case_windows"}
    tolerance_us = None
    if adjusted:
        required_cpu["cpu_adjust"] = "per_core_tick_clamp_v1"
        try:
            tick_hz = int(config_map["cpu_tick_hz"])
            tolerance_us = int(config_map["cpu_tolerance_us"])
        except (KeyError, ValueError) as error:
            raise ValueError(f"{path}: missing or invalid CPU endpoint tolerance configuration") from error
        if not 0 < tick_hz <= 1_000_000 or tolerance_us != (1_000_000 + tick_hz - 1) // tick_hz:
            raise ValueError(f"{path}: CPU endpoint tolerance must be exactly one configured tick")
    if any(config_map.get(key) != value for key, value in required_cpu.items()):
        raise ValueError(f"{path}: missing or unsupported CPU instrumentation fingerprint")
    try:
        cores = int(config_map["cpu_cores"])
    except (KeyError, ValueError) as error:
        raise ValueError(f"{path}: missing or invalid CPU core configuration") from error
    if cores not in (1, 2):
        raise ValueError(f"{path}: unsupported CPU core configuration")
    previous_end = 0
    for record in cpu_records:
        match = CPU_RE.fullmatch(record)
        if match is None or match["name"] in cpu_pages:
            raise ValueError(f"{path}: malformed or duplicate per-case CPU record")
        name = match["name"]
        sample = parse_cpu_fields(match["fields"], path, cores, aggregate=False, tolerance_us=tolerance_us)
        if sample.start_us < previous_end:
            raise ValueError(f"{path}: overlapping or non-monotonic CPU windows")
        previous_end = sample.end_us
        cpu_pages[name] = sample
    if set(cpu_pages) != set(raw_pages) or len(aggregate_cpu_records) != 1:
        raise ValueError(f"{path}: missing per-case CPU samples or aggregate")
    if any(sample.window_us != raw_pages[name].elapsed_us
           for name, sample in cpu_pages.items()):
        raise ValueError(f"{path}: CPU and FPS measured windows differ")
    cpu_aggregate = parse_cpu_fields(aggregate_cpu_records[0], path, cores, aggregate=True, tolerance_us=tolerance_us)
    for field in ("windows", "window_us", "total_us", "idle_us", "idle_adjust_us", "snapshot_us"):
        if getattr(cpu_aggregate, field) != sum(getattr(sample, field) for sample in cpu_pages.values()):
            raise ValueError(f"{path}: CPU aggregate does not equal case raw counters")
    if any(getattr(cpu_aggregate, field) != tuple(
            sum(getattr(sample, field)[core] for sample in cpu_pages.values()) for core in range(cores))
            for field in ("core_idle_us", "core_idle_adjust_us")) or cpu_aggregate.window_us != raw_wall_us:
        raise ValueError(f"{path}: CPU aggregate does not equal case/core raw counters")
    return cpu_pages, cpu_aggregate


def clean_log(text: str) -> str:
    return ANSI_RE.sub("", text).replace("\r", "")


def parse_log(path: Path) -> Run:
    return parse_log_text(path, clean_log(path.read_text(errors="replace")))


def boot_identity(path: Path, text: str) -> tuple[str, dict]:
    """Separate build identity from the environment that must match across builds."""
    if len(VERSION_RE.findall(text)) != 1 or sum(bool(RUN_RE.match(s)) for s in text.splitlines()) != 1:
        raise ValueError(f"{path}: expected one application boot and one run")

    def identity(pattern: str) -> str:
        values = re.findall(pattern, text)
        if len(values) != 1:
            raise ValueError(f"{path}: missing or repeated {pattern}")
        return values[0]

    elf = identity(r"ELF file SHA256:\s*([a-fA-F0-9]{8,64})").lower()
    env = {"idf": identity(r"app_init: ESP-IDF:\s*(\S+)"),
           "cpu_hz": int(identity(r"cpu_start: cpu freq:\s*(\d+) Hz"))}
    for key, pattern in (("psram_mhz", r"esp_psram: Speed:\s*(\d+)MHz"),
                         ("flash_mhz", r"SPI Speed\s*:\s*(\d+)MHz"),
                         ("revision", r"efuse_init: Chip rev:\s*(\S+)")):
        if match := re.search(pattern, text):
            env[key] = match[1]
    return elf, env


def matches_tenth(expected: float, reported: float, *, single: bool = False) -> bool:
    # Firmware stores page metrics as float, but computes aggregates as double.
    # Allow either rounding direction at a decimal tie, not a whole extra tenth.
    if single:
        expected = struct.unpack("f", struct.pack("f", expected))[0]
    return abs(expected - reported) <= 0.050000001


def validate_workload(path: Path, body: str, pages: dict[str, Page], config: dict[str, str],
                      manifest: dict[str, Case]) -> dict[str, Case]:
    """Bind each measured page to exactly one stable ID, category and dwell."""
    workload = {}
    name = None
    for line in body.splitlines():
        if line.startswith("bench: page "):
            if name is not None:
                raise ValueError(f"{path}: missing case identity on {name!r}")
            name = line.removeprefix("bench: page ")
        elif line.startswith("bench: case "):
            match = CASE_RE.fullmatch(line)
            if not match or name not in pages or name in workload or name not in manifest:
                raise ValueError(f"{path}: missing or duplicate case metadata")
            case = manifest[name]
            if (match[1], match[2]) != (case.case_id, case.category):
                raise ValueError(f"{path}: case identity or category mismatch on {name!r}")
            ms = int(match[3])
            expected = int(config["run_dwell_ms"]) if "run_dwell_ms" in config else case.dwell_ms
            if expected is None and config.get("protocol") in {"31", "32"}:
                if case.case_id == "P_COMPOSITES":
                    tab_ms = {"esp32c61": 20000, "esp32c3": 15000}.get(config.get("target"), 12000)
                    if config.get("keyboard_window_ms") != str(tab_ms):
                        raise ValueError(f"{path}: inconsistent composite tab duration")
                    expected = 3 * tab_ms
                elif case.case_id == "P_DRAWER":
                    expected = 7000
            if (not ms or ms // 1000 != pages[name].seconds or
                    (expected is not None and ms != expected)):
                raise ValueError(f"{path}: inconsistent case dwell on {name!r}")
            workload[name] = dataclasses.replace(case, dwell_ms=ms)
            name = None
    if name is not None or list(workload) != list(pages):
        raise ValueError(f"{path}: incomplete or unordered case metadata")
    return workload


def validate_paced(path: Path, body: str, workload: dict[str, Case], cadence: bool,
                   raw_pages: dict[str, RawPage] | None = None, *, partial: bool = False) -> dict[str, dict]:
    """Pair each paced record with its own cadence, never across a page or lap."""
    paced = {}
    current = cpu_name = None
    if partial:
        # A timed capture can stop in any line. A cut-off cadence still needs
        # its own immediately preceding paced record, never one from the lap above.
        body, _, fragment = body.rpartition("\n")
        if CADENCE_MARKER.search(fragment):
            previous = PACED_RE.fullmatch(body.rpartition("\n")[2])
            prefix = f"bench: cadence case={previous[1]} " if previous else ""
            if not previous or not (prefix.startswith(fragment) or fragment.startswith(prefix)):
                raise ValueError(f"{path}: orphan or mismatched trailing cadence")
    lines = iter(body.splitlines())
    for line in lines:
        if line.startswith("bench: page "):
            current = line.removeprefix("bench: page ")
            cpu_name = None
        elif line.startswith("bench: cpu["):
            cpu = CPU_RE.fullmatch(line)
            if not cpu or cpu["name"] != current:
                raise ValueError(f"{path}: misplaced CPU record")
            cpu_name = current
        elif line.startswith("bench: paced"):
            match = PACED_RE.fullmatch(line)
            if not match or cpu_name is None or current in paced or current not in workload:
                raise ValueError(f"{path}: malformed, misplaced or duplicate paced record")
            result = paced_metrics(match, workload[current])
            if cadence:
                record = next(lines, None)
                if record is not None or not partial:
                    result.update(cadence_metrics(record or "", match[1], result))
            if raw_pages is not None:
                raw = raw_pages[current]
                if (result["frames"], result["wall_us"], result["render_us"], result["submit_us"]) != (
                        raw.frames, raw.elapsed_us, raw.render_us, raw.submit_us):
                    raise ValueError(f"{path}: paced counters differ from detail on {current!r}")
            paced[current] = result
        elif CADENCE_MARKER.search(line):
            raise ValueError(f"{path}: misplaced or duplicate cadence record")
    expected = [name for name, case in workload.items() if case.target_hz]
    if list(paced) != (expected[:len(paced)] if partial else expected):
        raise ValueError(f"{path}: incomplete paced case coverage")
    return paced


def validate_activity(path: Path, body: str, workload: dict[str, Case]) -> dict[str, int]:
    """Repaint traffic alone never proves the selected driver ran."""
    work = {}
    evidence = set()
    current = None
    for line in body.splitlines():
        if line.startswith("bench: page "):
            current = line.removeprefix("bench: page ")
        elif line.startswith("bench: work["):
            match = re.fullmatch(r"bench: work\[(.+)\] units=([1-9]\d*) errors=0", line)
            if (not match or match[1] != current or current not in workload or
                    workload[current].target_hz or current in work):
                raise ValueError(f"{path}: invalid or duplicate workload activity on {current!r}")
            work[current] = int(match[2])
        elif line.startswith(("bench: dynamic qoi ", "bench: image scale ", "bench: clock ")):
            pattern = ACTIVITY_RE.get(workload[current].case_id) if current in work else None
            match = pattern.fullmatch(line) if pattern else None
            if not match or current in evidence:
                raise ValueError(f"{path}: malformed or repeated activity on {current!r}")
            units = int(match[1])
            if units != work[current] or (match.lastindex == 2 and int(match[2]) != 4 * units):
                raise ValueError(f"{path}: inconsistent activity on {current!r}")
            evidence.add(current)
    if set(work) != {name for name, case in workload.items() if not case.target_hz}:
        raise ValueError(f"{path}: missing workload activity")
    for name, case in workload.items():
        if case.case_id in ACTIVITY_RE and name not in evidence:
            raise ValueError(f"{path}: missing activity counters on {name!r}")
    return work


def parse_log_text(path: Path, text: str) -> Run:
    """Validate normalized monitor text from a file or one measured lap."""
    invalid = INVALID_RUNTIME_RE.search(text)
    if invalid:
        raise ValueError(
            f"{path}: invalid runtime sample ({invalid.group(0)})")
    versions = VERSION_RE.findall(text)
    if not versions:
        raise ValueError(f"{path}: app version not found")

    summary_marker = "bench: ---- summary ----"
    summary_offset = text.rfind(summary_marker)
    if summary_offset < 0:
        raise ValueError(f"{path}: measured summary not found")
    summary = text[summary_offset + len(summary_marker):]

    # A monitor may be left attached after the measured summary, causing the
    # benchmark to start another lap. Only associate transition samples from
    # the lap immediately preceding the final complete summary.
    previous_summary = text.rfind(summary_marker, 0, summary_offset)
    warmup_marker = "bench: warm-up lap done, measuring"
    measured_start = text.rfind(warmup_marker, 0, summary_offset)
    transition_start = max(previous_summary, measured_start, text.rfind("bench: measurement end", 0, summary_offset))
    if transition_start < 0:
        transition_start = 0
    transition_text = text[transition_start:summary_offset]

    pages: dict[str, Page] = {}
    transitions: dict[str, Transition] = {}
    active_fps: float | None = None
    wall_fps: float | None = None
    legacy_fps: float | None = None
    raw_frames: int | None = None
    raw_wall_us: int | None = None
    raw_busy_us: int | None = None
    busy_ratio: float | None = None
    config_values: dict[str, str] = {}
    drawer_result: tuple[int, int, int] | None = None
    page_flow_result: tuple[int, int, int] | None = None
    keyboard_result: tuple[
        int, int | None, int, int, int | None, int | None,
        int | None, int | None, str, str | None,
    ] | None = None
    grid_result: tuple[int, int, int] | None = None
    rotation_result: tuple[int, int] | None = None
    vector_results = {}
    storm_result: tuple[int, int, int, int | None] | None = None
    raw_pages: dict[str, RawPage] = {}
    ui_pages: dict[str, UiPage] = {}
    raw_ui_step_us = None
    viewport_pages = {}
    pressure_results = {}
    capacity_results = {}
    dropdown_result = None
    cpu_records: list[str] = []
    aggregate_cpu_records: list[str] = []
    for line in transition_text.splitlines():
        if line.startswith("bench: cpu["):
            cpu_records.append(line)
            continue
        match = VIEWPORT_RE.match(line)
        if match:
            if match["name"] in viewport_pages:
                raise ValueError(f"{path}: duplicate viewport on {match['name']!r}")
            viewport_pages[match["name"]] = {key: int(value) for key, value in match.groupdict().items() if key != "name"}
            continue
        match = UI_RE.match(line)
        if match:
            if match["name"] in ui_pages:
                raise ValueError(f"{path}: duplicate UI timing on {match['name']!r}")
            ui_pages[match["name"]] = UiPage(int(match["steps"]), int(match["step_us"]))
            continue
        match = PAGE_FLOW_RE.match(line)
        if match:
            page_flow_result = tuple(int(match[key]) for key in ("completed", "pages_mask", "errors"))
            continue
        match = VECTOR_RESULT_RE.match(line)
        if match:
            vector_results[match["name"]] = tuple(int(match[key]) for key in ("updates", "commands", "errors"))
            continue
        match = CAPACITY_RE.match(line)
        if match:
            capacity_results[match["name"]] = match.groupdict()
            continue
        match = DROPDOWN_RE.match(line)
        if match:
            dropdown_result = tuple(map(int, match.groups()))
            continue
        match = PRESSURE_RE.match(line)
        if match:
            if match["name"] in pressure_results:
                raise ValueError(f"{path}: duplicate pressure on {match['name']!r}")
            pressure_results[match["name"]] = match.groupdict()
            continue
        match = DETAIL_RE.match(line)
        if line.startswith("bench: detail[") and not match:
            raise ValueError(f"{path}: malformed detail record")
        if match:
            values = match.groupdict()
            if values["name"] in raw_pages:
                raise ValueError(f"{path}: duplicate detail record on {values['name']!r}")
            raw_pages[values["name"]] = RawPage(
                frames=int(values["frames"]),
                elapsed_us=int(values["elapsed"]),
                busy_us=int(values["busy"]),
                render_us=int(values["render"]),
                submit_us=int(values["submit"]),
                service_steps=int(values["steps"]),
                service_us=int(values["service"]),
                commands=int(values["commands"]),
            )
            continue
        match = ROTATION_RESULT_RE.match(line)
        if match:
            if int(match.group("errors")) != 0:
                raise ValueError(
                    f"{path}: benchmark workload reported command errors")
            rotation_result = (
                int(match.group("updates")), int(match.group("commands")))
            continue
        match = STORM_RESULT_RE.match(line)
        if match:
            storm_result = (
                int(match.group("updates")),
                int(match.group("commands")),
                int(match.group("rejected")),
                int(match.group("errors"))
                    if match.group("errors") is not None else None,
            )
            continue
        match = ERROR_COUNTER_RE.match(line) or WHEEL_ERROR_RE.match(line)
        if match and int(match.group("errors")) != 0:
            raise ValueError(
                f"{path}: benchmark workload reported command errors")
        match = TRANSITION_RE.match(line)
        if match:
            values = match.groupdict()
            if values["name"] in transitions:
                raise ValueError(f"{path}: duplicate transition on {values['name']!r}")
            transitions[values["name"]] = Transition(
                count=int(values["count"]),
                errors=int(values["errors"]),
                no_visual=int(values["no_visual"]),
                frames=int(values["frames"]),
                frames_avg=float(values["frames_avg"]),
                latency_avg_us=float(values["latency_avg"]),
                p50_us=int(values["p50"]),
                p95_us=int(values["p95"]),
                max_us=int(values["maximum"]),
                snapshot=int(values["snapshot"]),
                direct=int(values["direct"]),
                inplace=int(values["inplace"]),
                streamed=int(values["streamed"]),
                path_failures=int(values["path_failures"]),
                latency_samples=int(values["samples"])
                    if values["samples"] is not None else None,
            )
            continue
        match = DRAWER_RE.match(line)
        if match:
            drawer_result = (
                int(match.group("opens")),
                int(match.group("closes")),
                int(match.group("errors")),
            )
            continue
        match = KEYBOARD_RE.match(line)
        if match:
            keyboard_result = (
                int(match.group("presses")),
                int(match.group("completed"))
                    if match.group("completed") is not None else None,
                int(match.group("updates")),
                int(match.group("backspaces")),
                int(match.group("overflows"))
                    if match.group("overflows") is not None else None,
                int(match.group("mismatches"))
                    if match.group("mismatches") is not None else None,
                int(match.group("errors"))
                    if match.group("errors") is not None else None,
                int(match.group("capacity"))
                    if match.group("capacity") is not None else None,
                match.group("final"),
                match.group("expected"),
            )
            continue
        match = GRID_RE.match(line)
        if match:
            grid_result = (
                int(match.group("binds")),
                int(match.group("drags")),
                int(match.group("errors")),
            )
    startup = True

    def set_config(key: str, value: str) -> None:
        if key in CADENCE_CONFIG and (not startup or key in config_values):
            raise ValueError(f"{path}: misplaced or duplicate config {key}")
        previous = config_values.setdefault(key, value)
        if previous != value:
            raise ValueError(f"{path}: conflicting config {key}={previous} and {value}")

    run_mode = "full"
    run_headers = []
    for line in text.splitlines():
        if line.startswith(("bench: page ", warmup_marker)):
            startup = False
        match = RUN_RE.match(line)
        if match:
            run_mode = match.group("mode")
            run_headers.append(line)
            if run_mode != "full":
                set_config("run_mode", run_mode)
                if match.group("case") is not None:
                    set_config("run_case", match.group("case"))
                if match.group("dwell") is not None:
                    set_config("run_dwell_ms", match.group("dwell"))
            continue
        match = CONFIG_RE.match(line)
        if match:
            for item in match.group("values").split():
                if "=" in item:
                    key, value = item.split("=", 1)
                    set_config(key, value)
            continue
        match = RESOLVED_CONFIG_RE.search(line)
        if match:
            for item in match.group("values").split():
                if "=" in item:
                    key, value = item.split("=", 1)
                    set_config(f"resolved_{key}", value)
    config = tuple(sorted(config_values.items())) if config_values else None
    for line in summary.splitlines():
        if line.startswith("bench: aggregate cpu"):
            aggregate_cpu_records.append(line.removeprefix("bench: aggregate cpu"))
            continue
        match = AGGREGATE_UI_RE.match(line)
        if match:
            if raw_ui_step_us is not None:
                raise ValueError(f"{path}: duplicate UI-step aggregate")
            raw_ui_step_us = int(match["step_us"])
            continue
        match = ROW_RE.match(line)
        if match:
            values = match.groupdict()
            if values["name"] in pages:
                raise ValueError(f"{path}: duplicate summary row on {values['name']!r}")
            pages[values["name"]] = Page(
                wall_fps=float(values["wall"]),
                busy_fps=float(values["busy"]),
                render_ms=float(values["render"]),
                submit_ms=float(values["submit"]),
                service_us=float(values["service"])
                    if values["service"] is not None else None,
                commands_s=float(values["commands"])
                    if values["commands"] is not None else None,
                seconds=int(values["seconds"]),
            )
            continue
        match = AGGREGATE_ACTIVE_RE.match(line) or \
            HISTORICAL_AGGREGATE_BUSY_RE.match(line)
        if match:
            if active_fps is not None:
                raise ValueError(f"{path}: duplicate active throughput")
            active_fps = float(match.group("fps"))
            continue
        match = AGGREGATE_WALL_RE.match(line)
        if match:
            if wall_fps is not None:
                raise ValueError(f"{path}: duplicate wall throughput")
            wall_fps = float(match.group("fps"))
            continue
        match = AGGREGATE_RAW_RE.match(line)
        if match:
            if raw_frames is not None:
                raise ValueError(f"{path}: duplicate aggregate raw counters")
            raw_frames = int(match.group("frames"))
            raw_wall_us = int(match.group("wall_us"))
            raw_busy_us = int(match.group("busy_us"))
            if match["ratio"] is not None:
                busy_ratio = float(match["ratio"])
            continue
        match = LEGACY_RE.match(line) or HISTORICAL_WEIGHTED_RE.match(line)
        if match:
            legacy_fps = float(match.group("fps"))

    if (active_fps is None and legacy_fps is None) or not pages:
        raise ValueError(f"{path}: incomplete measured summary")
    config_map = dict(config) if config is not None else {}
    # Up to protocol 7 a streamed transition was counted only as streamed;
    # from 8 on streamed is a delivery axis that overlaps the source routes,
    # so only those three account for the samples.
    try:
        protocol = int(config_map.get("protocol", 0))
    except ValueError as error:
        raise ValueError(f"{path}: invalid benchmark protocol") from error
    workload = {}
    paced = {}
    work_units = {}
    boot = None
    if protocol > 32:
        raise ValueError(f"{path}: unsupported benchmark protocol {protocol}")
    if protocol < 31 and ("bench: paced " in text or config_map.get("applications") == "v2"):
        raise ValueError(f"{path}: paced pages require protocol 31 or 32")
    if protocol == 32:
        if (config_map.get("protocol") != "32" or
                any(config_map.get(k) != v for k, v in CADENCE_CONFIG.items())):
            raise ValueError(f"{path}: invalid protocol 32 cadence or cancel timing configuration")
    elif CADENCE_CONFIG.keys() & config_map.keys() or CADENCE_MARKER.search(text):
        raise ValueError(f"{path}: cadence and visual cancel timing require protocol 32")
    if protocol >= 18:
        manifest = case_manifest(protocol)
        cases = {case.case_id: name for name, case in manifest.items()}
        if protocol < 23:
            cases.pop("P_EFFECTS", None)
        if protocol < 20:
            cases = {key: value for key, value in cases.items() if not key.startswith("P_VECTOR_")}
        elif protocol < 21:
            cases.pop("P_VECTOR_MORPH", None)
        if protocol < 22:
            for added in ("P_VECTOR_MOVE", "P_VECTOR_FIT", "P_VECTOR_STYLE", "P_VECTOR_EYES"):
                cases.pop(added, None)
        if protocol == 18:
            cases = {key: value for key, value in cases.items()
                     if not key.startswith("P_LOAD") and key != "P_DROPDOWN"}
        if run_mode == "full":
            expected_pages = set(cases.values())
        elif (run_mode == "soak" and config_map.get("run_case") in cases and
              not manifest[cases[config_map["run_case"]]].target_hz):
            expected_pages = {cases[config_map["run_case"]]}
        else:
            raise ValueError(f"{path}: invalid benchmark case selection")
        if set(pages) != expected_pages:
            raise ValueError(f"{path}: incomplete or unexpected case coverage")
        if protocol >= 31:
            boot = boot_identity(path, text)
            if not all(config_map.get(k) for k in ("target", "logical", "pixel", "panel",
                                                   "rotation", "drawbuf", "target_hz")):
                raise ValueError(f"{path}: incomplete hardware fingerprint")
            if (len(re.findall(r"^bench: measured lap=[1-9]\d* complete$", transition_text, re.M)) != 1 or
                    len(re.findall(r"^bench: measurement end$", summary, re.M)) != 1):
                raise ValueError(f"{path}: expected a completed lap and one measurement trailer")
            if run_mode == "full":
                header = f"bench: run mode=full cases={len(manifest)}"
            else:
                title = cases[config_map["run_case"]]
                case = manifest[title]
                header = (f'bench: run mode=soak case={case.case_id} name="{title}" '
                          f'category={case.category} dwell_ms={config_map.get("run_dwell_ms")}')
            if (config_map.get("sample_start") != "after_setup" or config_map.get("applications") != "v2" or
                    re.search(r"^apps:", text, re.M) or measured_start < 0 or run_headers != [header] or
                    (run_mode == "full" and "run_dwell_ms" in config_map)):
                raise ValueError(f"{path}: invalid unified benchmark configuration")
            order = [name for name in manifest if name in expected_pages]
            if any(list(records) != order for records in (pages, raw_pages, pressure_results, viewport_pages, ui_pages)):
                raise ValueError(f"{path}: incomplete or unordered page records")
            workload = validate_workload(path, transition_text, pages, config_map, manifest)
            if run_mode == "full":
                # A lone warm-up delimiter cannot establish that every case ran.
                if (text.count(warmup_marker) != 1 or
                        validate_workload(path, text[:measured_start], pages, config_map, manifest) != workload):
                    raise ValueError(f"{path}: warm-up and measured workloads differ")
            warmup = text[:measured_start]
            if protocol == 32 and ("bench: paced" in warmup or CADENCE_MARKER.search(warmup)):
                validate_paced(path, warmup, workload, cadence=True)
            if protocol == 32 and CADENCE_MARKER.search(summary):
                # The trailer is unique (checked above). Never borrow records
                # from a subsequent lap or hide boot/runtime errors by trimming text.
                measured_summary, tail = re.split(r"^bench: measurement end$", summary, flags=re.M)
                if CADENCE_MARKER.search(measured_summary):
                    raise ValueError(f"{path}: misplaced cadence in measured summary")
                validate_paced(path, tail, workload, cadence=True, partial=True)
            paced = validate_paced(path, transition_text, workload, cadence=protocol == 32, raw_pages=raw_pages)
            work_units = validate_activity(path, transition_text, workload)
            if set(transitions) != {name for name, case in workload.items()
                                    if case.case_id.startswith(("TRANSITION_", "DRAG_"))}:
                raise ValueError(f"{path}: incomplete or unexpected transition coverage")
        if any(page.frames == 0 for page in raw_pages.values()):
            raise ValueError(f"{path}: case produced no rendered frames")
        if set(pressure_results) != set(pages):
            raise ValueError(f"{path}: missing per-case pressure evidence")
        if config_map.get("pressure") not in {"full", "native"}:
            raise ValueError(f"{path}: missing pressure configuration")
        for name, result in pressure_results.items():
            ticks, requests, accepted, rejected, errors = (
                int(result[key]) for key in
                ("ticks", "requests", "accepted", "rejected", "errors"))
            if ticks == 0 or errors or requests != accepted + rejected:
                raise ValueError(f"{path}: invalid pressure accounting on {name!r}")
            expected_mode = "transition" if name in transitions else config_map["pressure"]
            if name in paced:
                expected_mode = "native"
            if result["mode"] != expected_mode or \
                    result["period"] != config_map.get("pressure_ms"):
                raise ValueError(f"{path}: pressure mode mismatch on {name!r}")
            if result["mode"] == "full":
                if requests != ticks or accepted == 0:
                    raise ValueError(f"{path}: missing repaint load on {name!r}")
            elif requests:
                raise ValueError(f"{path}: unexpected repaint load on {name!r}")
    if protocol >= 27:
        timing = config_map.get("ui_timing")
        allowed_timing = {"step", "off"} if protocol >= 28 else {"step"}
        service_profile = config_map.get("service_profile")
        if config_map.get("reset") != "page" or timing not in allowed_timing:
            raise ValueError(f"{path}: missing deterministic page reset or UI timing configuration")
        if protocol >= 28 and service_profile not in {"on", "off"}:
            raise ValueError(f"{path}: missing service profiling configuration")
        if protocol >= 28 and service_profile == "off" and timing != "off":
            raise ValueError(f"{path}: UI timing requires service profiling")
        if protocol >= 28 and service_profile == "off" and any(
                item.service_steps or item.service_us or item.commands for item in raw_pages.values()):
            raise ValueError(f"{path}: unavailable service counters must be zero")
        if set(ui_pages) != set(pages):
            raise ValueError(f"{path}: missing per-page UI-step timing")
        if timing == "step" and any(item.steps == 0 or item.step_us == 0
                                    for item in ui_pages.values()):
            raise ValueError(f"{path}: missing per-page UI-step timing")
        if timing == "off" and any(item.steps != 0 or item.step_us != 0
                                   for item in ui_pages.values()):
            raise ValueError(f"{path}: unavailable UI-step timing must be zero")
        if set(viewport_pages) != set(pages) or any(item["started"] > item["attempts"]
                                                   for item in viewport_pages.values()):
            raise ValueError(f"{path}: missing or invalid viewport snapshot counters")
        if raw_ui_step_us is None or sum(item.step_us for item in ui_pages.values()) != raw_ui_step_us:
            raise ValueError(f"{path}: UI-step aggregate does not equal page totals")
        if timing == "off":
            ui_pages = {}
    if protocol >= 26 and "page flow" in pages:
        if page_flow_result is None or page_flow_result[0] < 3 or \
                page_flow_result[1] != 7 or page_flow_result[2] != 0:
            raise ValueError(f"{path}: page flow must complete a cycle through all three pages without errors")
    if protocol >= 24 and "messages" in pages:
        messages = re.findall(
            r"^bench: messages count=(\d+) first=(\d+) errors=(\d+) "
            r"up=(\d+) down=(\d+) prepends=(\d+) appends=(\d+)$",
            transition_text, re.MULTILINE)
        if not messages:
            raise ValueError(f"{path}: missing message workload counters")
        count, first, errors, up, down, prepends, appends = map(int, messages[-1])
        if errors or up == 0 or prepends > 1 or appends > 1 or \
                count != 32 + 4 * prepends + appends or first != 8 - 4 * prepends:
            raise ValueError(f"{path}: invalid message workload counters")
        if "messages" not in raw_pages:
            raise ValueError(f"{path}: missing message timing counters")
        if raw_pages["messages"].elapsed_us >= 3_000_000 and \
                (down == 0 or prepends != 1 or appends != 1):
            raise ValueError(f"{path}: incomplete timed message workload")
        if protocol >= 25 and up + down < raw_pages["messages"].frames - 1:
            raise ValueError(f"{path}: message scrolling did not keep pace with rendering")
    if protocol >= 23 and "effects mixed" in pages:
        effects = re.findall(r"^bench: effects updates=(\d+) commands=(\d+) errors=(\d+) published=(\d+) failed=(\d+)$", transition_text, re.MULTILINE)
        if not effects or int(effects[-1][0]) == 0 or int(effects[-1][1]) != 5 * int(effects[-1][0]) or int(effects[-1][2]) != 0 or int(effects[-1][3]) == 0 or int(effects[-1][4]) != 0:
            raise ValueError(f"{path}: missing or invalid mixed effects workload")
    if protocol >= 19:
        if protocol >= 20:
            for case, (name, _) in VECTOR_CASES.items():
                if name not in pages:
                    continue
                result = vector_results.get(name)
                if (result is None or result[0] == 0 or result[1] != expected_commands(case, result[0])
                        or result[2] != 0 or (protocol >= 31 and result[0] != work_units[name])):
                    raise ValueError(f"{path}: missing or invalid vector workload on {name!r}")
            if protocol >= 22 and "vector eyes" in pages:
                eyes = re.findall(r"^bench: eyes open=(\d+) closed=(\d+) errors=(\d+)$", transition_text, re.MULTILINE)
                if not eyes or int(eyes[-1][0]) == 0 or int(eyes[-1][1]) == 0 or int(eyes[-1][2]) != 0:
                    raise ValueError(f"{path}: eye animation did not reach open and closed states")
        if "bench: measurement end" not in summary:
            raise ValueError(f"{path}: incomplete measurement trailer")
        if config_map.get("queue_metric") != "drained" or \
                config_map.get("hud") != "results-only" or \
                config_map.get("touch") not in {"disabled", "diagnostic"} or \
                not re.fullmatch(r"[0-9a-fA-F]{8}", config_map.get("bundle_crc", "")):
            raise ValueError(f"{path}: missing measurement isolation configuration")
        geometry = re.fullmatch(r"(\d+)x(\d+)", config_map.get("logical", ""))
        for count in (1, 8, 32, 64):
            name = f"blend load x{count}"
            if name in pages:
                result = capacity_results.get(name)
                if result is None or int(result["objects"]) != count or \
                        int(result["alpha"]) != 128 or \
                        int(result["w"]) == 0 or int(result["h"]) == 0:
                    raise ValueError(f"{path}: invalid capacity workload on {name!r}")
                if geometry is None:
                    raise ValueError(f"{path}: missing capacity display geometry")
                width, height = map(int, geometry.groups())
                expected_box = (width // 4, max(20, (height - max(50, height // 5) - 20) // 3))
                if (int(result["w"]), int(result["h"])) != expected_box:
                    raise ValueError(f"{path}: inconsistent capacity geometry on {name!r}")
        if "dropdown select" in pages and (dropdown_result is None or
                dropdown_result[0] == 0 or dropdown_result[1] != 0):
            raise ValueError(f"{path}: invalid dropdown interaction")
        if "drawer" in pages and drawer_result is None:
            raise ValueError(f"{path}: missing drawer interaction result")
        for prefix in ("bench: codecs ", "bench: dynamic image "):
            if not any(line.startswith(prefix) for line in summary.splitlines()):
                raise ValueError(f"{path}: missing media measurement trailer")
        for line in summary.splitlines():
            if line.startswith(("bench: codecs ", "bench: dynamic image ")):
                failure = re.search(r" failed=(\d+)", line)
                if failure is None or int(failure[1]) != 0:
                    raise ValueError(f"{path}: media workload failure")
        for name, result in transitions.items():
            if result.path_failures or (name in {"cross fade", "fade through black"}
                                       and result.no_visual):
                raise ValueError(f"{path}: non-rendered transition on {name!r}")
    if protocol >= 14 and "image rotation" in pages:
        if rotation_result is None:
            raise ValueError(f"{path}: missing image rotation workload result")
        updates, commands = rotation_result
        if updates == 0 or commands != updates * 2 or (protocol >= 31 and updates != work_units["image rotation"]):
            raise ValueError(
                f"{path}: invalid image rotation workload result"
                f" (updates={updates}, commands={commands})")
    for name, transition in transitions.items():
        if protocol >= 18 and transition.latency_samples != min(transition.count, 16):
            raise ValueError(f"{path}: invalid transition latency window on {name!r}")
        if transition.count == 0 or transition.errors != 0:
            raise ValueError(
                f"{path}: invalid transition sample {name!r}"
                f" (count={transition.count}, errors={transition.errors})")
        if protocol >= 30 and not 0 <= transition.p50_us <= transition.p95_us <= transition.max_us:
            raise ValueError(f"{path}: inconsistent transition latency for {name}")
        if protocol >= 31:
            # The nearest-rank P95 of at most 16 values is their maximum.
            # Only a wrapped window can omit the all-time maximum.
            if (transition.count != work_units[name] or transition.frames > raw_pages[name].frames or
                    not matches_tenth(transition.frames / transition.count, transition.frames_avg) or
                    transition.max_us > raw_pages[name].elapsed_us or
                    transition.latency_avg_us > transition.max_us or
                    (transition.count <= 16 and transition.p95_us != transition.max_us)):
                raise ValueError(f"{path}: inconsistent transition counters on {name!r}")
        selected = transition.snapshot + transition.direct + \
            transition.inplace + transition.path_failures
        if protocol < 8:
            selected += transition.streamed
        is_drag = name in {
            "drag commit", "drag cancel", "drag flick", "drag slide fade"
        }
        if not is_drag and selected != transition.count:
            raise ValueError(
                f"{path}: transition path count mismatch on {name!r}")
        if name in {"cross fade", "fade through black"}:
            # Cross-fade can degrade to a direct fade-through-black when
            # snapshots are unavailable. Only paths that still fail to render
            # are recorded as both a path failure and a no-visual sample.
            expected_no_visual = transition.path_failures
        elif name == "drag cancel" and protocol < 32:
            # Historical release-only timing did not cover the return animation.
            expected_no_visual = None
        else:
            expected_no_visual = 0
        if protocol == 32 and name == "drag cancel" and transition.frames < transition.count:
            raise ValueError(f"{path}: insufficient visual frames for drag cancel")
        if (transition.no_visual > transition.count or
                expected_no_visual is not None and transition.no_visual != expected_no_visual):
            raise ValueError(
                f"{path}: unexpected no-visual count on {name!r}")
    if drawer_result is not None:
        valid_drawer = drawer_result == (3, 3, 0)
        if run_mode == "soak" or protocol >= 18:
            valid_drawer = drawer_result[0] > 0 and \
                drawer_result[0] == drawer_result[1] and \
                drawer_result[2] == 0
        if not valid_drawer:
            raise ValueError(
                f"{path}: invalid drawer cycle"
                f" (opens={drawer_result[0]}, closes={drawer_result[1]},"
                f" errors={drawer_result[2]})")
    if protocol >= 17 and "render storm" in pages:
        if storm_result is None:
            raise ValueError(f"{path}: missing render storm workload result")
        updates, commands, rejected, errors = storm_result
        if (protocol >= 18 and errors != 0) or errors or \
                updates == 0 or commands != updates * 9 or rejected >= commands:
            raise ValueError(
                f"{path}: invalid render storm workload result"
                f" (updates={updates}, commands={commands},"
                f" rejected={rejected})")
    if "composites" in pages:
        if keyboard_result is None:
            raise ValueError(f"{path}: missing keyboard interaction result")
        presses, completed, updates, backspaces, overflows, mismatches, \
            keyboard_errors, capacity, final_text, expected = keyboard_result
        if presses == 0 or updates == 0 or backspaces == 0 or not final_text:
            raise ValueError(
                f"{path}: invalid keyboard interaction"
                f" (presses={presses}, updates={updates},"
                f" backspaces={backspaces}, final={final_text!r})")
        if protocol >= 15:
            if None in {
                    completed, overflows, mismatches, keyboard_errors,
                    capacity, expected,
            }:
                raise ValueError(
                    f"{path}: incomplete keyboard correctness result")
            if completed != presses or updates != completed or \
                    overflows != 0 or mismatches != 0 or \
                    keyboard_errors != 0 or final_text != expected or \
                    capacity is None or len(final_text.encode()) > capacity:
                raise ValueError(
                    f"{path}: invalid keyboard correctness"
                    f" (presses={presses}, completed={completed},"
                    f" updates={updates}, overflows={overflows},"
                    f" mismatches={mismatches}, errors={keyboard_errors},"
                    f" capacity={capacity}, final={final_text!r},"
                    f" expected={expected!r})")
            if protocol >= 16 and (capacity <= 63 or
                                   len(final_text.encode()) <= 63):
                raise ValueError(
                    f"{path}: keyboard long-text path was not exercised"
                    f" (capacity={capacity}, bytes="
                    f"{len(final_text.encode())})")
    if "grid album" in pages:
        if grid_result is None:
            raise ValueError(f"{path}: missing grid interaction result")
        binds, drags, errors = grid_result
        if binds == 0 or drags == 0 or errors != 0:
            raise ValueError(
                f"{path}: invalid grid interaction"
                f" (binds={binds}, drags={drags}, errors={errors})")
    if protocol >= 9:
        if raw_frames is None:
            raise ValueError(f"{path}: missing aggregate raw counters")
        if set(raw_pages) != set(pages):
            raise ValueError(
                f"{path}: per-page raw counter set does not match summary")
        for name, page in pages.items():
            raw = raw_pages[name]
            if raw.elapsed_us == 0 or raw.busy_us == 0 or raw.frames == 0:
                raise ValueError(f"{path}: zero raw counter on {name!r}")
            # Render/submit are nested in busy time. Service runs separately
            # on the same task; UI steps straddle the timer callbacks.
            if (raw.render_us + raw.submit_us > raw.busy_us or
                    raw.busy_us + raw.service_us > raw.elapsed_us or
                    (not raw.service_steps and (raw.service_us or raw.commands))):
                raise ValueError(f"{path}: inconsistent page timing on {name!r}")
            dwell_ms = int(config_map.get("run_dwell_ms", page.seconds * 1000))
            if protocol >= 29 and (page.seconds != dwell_ms // 1000 or raw.elapsed_us < dwell_ms * 1000):
                raise ValueError(f"{path}: inconsistent page dwell on {name!r}")
            expected = (
                raw.frames * 1_000_000.0 / raw.elapsed_us,
                raw.frames * 1_000_000.0 / raw.busy_us,
                raw.render_us / 1000.0 / raw.frames,
                raw.submit_us / 1000.0 / raw.frames,
                raw.service_us / raw.service_steps
                    if raw.service_steps else 0.0,
                raw.commands * 1_000_000.0 / raw.elapsed_us,
            )
            reported = (
                page.wall_fps, page.busy_fps, page.render_ms,
                page.submit_ms, page.service_us or 0.0,
                page.commands_s or 0.0,
            )
            if any(not matches_tenth(a, b, single=True) for a, b in zip(expected, reported)):
                raise ValueError(
                    f"{path}: summary row does not match raw data on {name!r}")
    if raw_frames is not None:
        if raw_wall_us == 0 or raw_busy_us == 0:
            raise ValueError(f"{path}: invalid zero aggregate raw time")
        raw_wall_fps = raw_frames * 1000000.0 / raw_wall_us
        raw_active_fps = raw_frames * 1000000.0 / raw_busy_us
        if wall_fps is None or not matches_tenth(raw_wall_fps, wall_fps):
            raise ValueError(f"{path}: wall aggregate does not match raw data")
        if active_fps is None or not matches_tenth(raw_active_fps, active_fps):
            raise ValueError(
                f"{path}: active aggregate does not match raw data")
        if busy_ratio is not None and not matches_tenth(raw_busy_us * 100.0 / raw_wall_us, busy_ratio):
            raise ValueError(f"{path}: render busy ratio does not match raw data")
        if protocol >= 9 and (
                sum(item.frames for item in raw_pages.values()) != raw_frames or
                sum(item.elapsed_us for item in raw_pages.values()) !=
                raw_wall_us or
                sum(item.busy_us for item in raw_pages.values()) !=
                raw_busy_us):
            raise ValueError(
                f"{path}: aggregate raw counters do not equal page totals")
    if config_map.get("service_profile") == "off":
        pages = {name: dataclasses.replace(page, service_us=None, commands_s=None)
                 for name, page in pages.items()}
    cpu_pages: dict[str, CpuSample] = {}
    cpu_aggregate = None
    if protocol >= 29:
        cpu_pages, cpu_aggregate = validate_cpu_records(
            path, cpu_records, aggregate_cpu_records, config_map, raw_pages, raw_wall_us)
    if active_fps is not None:
        return Run(versions[-1], active_fps, "lap_active_fps" if protocol >= 31 else "aggregate_active_fps",
                   wall_fps, legacy_fps, pages, transitions, config, raw_frames,
                   raw_wall_us, raw_busy_us, ui_pages, raw_ui_step_us, viewport_pages,
                   cpu_pages, cpu_aggregate, raw_pages if protocol >= 9 else {}, workload, paced, work_units, boot)
    return Run(versions[-1], legacy_fps, "legacy_weighted_busy_score",
               None, legacy_fps, pages, transitions, config, None, None, None)


def percent(current: float, baseline: float) -> float:
    return (current / baseline - 1.0) * 100.0


def format_delta(current: float | None, baseline: float | None) -> str:
    return f"{percent(current, baseline):+.1f}%" if baseline and current is not None else "—"


def cancel_note(config: dict) -> str:
    if config.get("protocol") == "32":
        return "Drag cancel: release to gsp_transition_cancel return (visual end at the backend, not scanout)."
    return "Drag cancel: release-only timing, not the return animation duration."


def cadence_table(groups: dict[str, list[dict]]) -> list[str]:
    """Use the same per-run ratios for a single pair and independent boot medians."""
    first = next(iter(groups.values()))[0]
    names = [name for name, row in first.items() if "slot_execution_pct" in row]
    if not names:
        return []
    lines = ["", "Paced cadence (per-group medians). Slots = updates / scheduled slots. "
             "Changes count integer position changes only, not verified pixel changes.",
             "Repeated positions may need fewer commits. * Some run had more commits than changes, "
             "not an efficiency gain.", "",
             "| Case | Group | Slots % | Unchanged | Changes | Commits/change % | Late gaps | P50 µs | P95−P50 µs | "
             "Longest late run | Longest skipped run |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name in names:
        for label, runs in groups.items():
            rows = [run[name] for run in runs]

            def mid(key):
                return median(row[key] for row in rows)

            unchanged = changes = ratio = "—"
            if "position_changes" in rows[0]:
                unchanged = f"{mid('unchanged'):g}"
                changes = f"{mid('position_changes'):g}"
                ratio = f"{mid('commits_per_change_pct'):.2f}"
                if any(row["commits_exceed_changes"] for row in rows):
                    ratio += "*"
            lines.append(f"| {name} | {label} | {mid('slot_execution_pct'):.2f} | {unchanged} | {changes} | {ratio} | "
                         f"{mid('late'):g} | {mid('p50_commit_gap_us'):g} | {mid('p95_minus_p50_us'):g} | "
                         f"{mid('max_late_run'):g} | {mid('max_skip_run'):g} |")
    return lines


def print_cases(device: str, baseline: Run, current: Run) -> None:
    print(f"\n### {device}: `{baseline.version}` → `{current.version}`\n")
    print("| Case | Target Hz | Baseline wall FPS | Current wall FPS | Delta | "
          "Baseline CPU % | Current CPU % | CPU Δ pp | Commit P95 Δ | Late Δ pp |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for name, case in baseline.workload.items():
        old = baseline.throughput(name, wall=True)
        new = current.throughput(name, wall=True)
        old_cpu, new_cpu = (run.cpu_pages[name].raw_busy_percent for run in (baseline, current))
        gap = late = "—"
        if case.target_hz:
            a, b = baseline.paced[name], current.paced[name]
            gap = format_delta(b["p95_commit_gap_us"], a["p95_commit_gap_us"])
            late = f"{b['late_pct'] - a['late_pct']:+.2f}"
        print(f"| {name} | {case.target_hz or '—'} | {old:.2f} | {new:.2f} | {format_delta(new, old)} | "
              f"{old_cpu:.2f} | {new_cpu:.2f} | {new_cpu - old_cpu:+.2f} | {gap} | {late} |")
    for line in cadence_table({"Baseline": [baseline.paced], "Current": [current.paced]}):
        print(line)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pair",
        action="append",
        nargs=3,
        metavar=("DEVICE", "BASELINE_LOG", "CURRENT_LOG"),
        required=True,
        help="device label and the two IDF monitor logs; repeat per device",
    )
    parser.add_argument(
        "--details",
        action="store_true",
        help="also print per-page busy-FPS deltas",
    )
    args = parser.parse_args()

    parsed: list[tuple[str, Run, Run]] = []
    for device, baseline_path, current_path in args.pair:
        baseline = parse_log(Path(baseline_path))
        current = parse_log(Path(current_path))
        if dict(baseline.config or ()).get("protocol") != dict(current.config or ()).get("protocol"):
            raise ValueError(f"{device}: benchmark protocol mismatch")
        if baseline.boot and current.boot:
            if baseline.boot[1] != current.boot[1]:
                raise ValueError(f"{device}: board revision, clock or ESP-IDF mismatch")
            if baseline.cpu_pages == current.cpu_pages and baseline.raw_pages == current.raw_pages:
                raise ValueError(f"{device}: duplicate measurement; use independent boots")
        if baseline.metric != current.metric:
            raise ValueError(
                f"{device}: metric mismatch ({baseline.metric} vs "
                f"{current.metric}); do not compare different statistics")
        if set(baseline.pages) != set(current.pages) or baseline.workload != current.workload:
            raise ValueError(
                f"{device}: page set mismatch; do not compare"
                " different workloads")
        if set(baseline.transitions) != set(current.transitions):
            raise ValueError(
                f"{device}: transition set mismatch; do not compare"
                " different workloads")
        for name, old in baseline.pages.items():
            if old.seconds != current.pages[name].seconds:
                raise ValueError(
                    f"{device}: dwell mismatch on {name!r}; do not compare"
                    " different workloads")
        if baseline.config is not None and current.config is not None and \
                baseline.config != current.config:
            raise ValueError(
                f"{device}: benchmark configuration mismatch; do not"
                " compare different target/display configurations")
        parsed.append((device, baseline, current))
    historical = [pair for pair in parsed if not pair[1].workload]
    if historical:
        print("| Device | Baseline | Current | Metric | Baseline | Current | Delta |"
              " Wall baseline | Wall current | Wall delta |")
        print("|---|---:|---:|---|---:|---:|---:|---:|---:|---:|")
    for device, baseline, current in historical:
        delta = format_delta(current.throughput(), baseline.throughput())
        if baseline.wall_fps is not None and current.wall_fps is not None:
            wall_delta = format_delta(current.throughput(wall=True), baseline.throughput(wall=True))
            wall_values = (
                f"{baseline.wall_fps:.1f} | {current.wall_fps:.1f} | "
                f"{wall_delta}")
        else:
            wall_values = "— | — | —"
        print(
            f"| {device} | `{baseline.version}` | `{current.version}` | "
            f"{baseline.metric} | {baseline.score_fps:.1f} | "
            f"{current.score_fps:.1f} | {delta} | {wall_values} |"
        )

    if any(baseline.cpu_aggregate and current.cpu_aggregate for _, baseline, current in historical):
        print("\n| Device | Baseline CPU busy | Current CPU busy | Change (percentage points) |")
        print("|---|---:|---:|---:|")
        for device, baseline, current in historical:
            if baseline.cpu_aggregate and current.cpu_aggregate:
                old = baseline.cpu_aggregate.busy_percent
                new = current.cpu_aggregate.busy_percent
                print(f"| {device} | {old:.2f}% | {new:.2f}% | {new - old:+.2f} |")

    for device, baseline, current in parsed:
        if baseline.workload:
            print_cases(device, baseline, current)

    if args.details:
        for device, baseline, current in parsed:
            print(f"\n### {device}\n")
            print("| Page | Baseline busy FPS | Current busy FPS | Delta | "
                  "Baseline service us | Current service us | Delta |")
            print("|---|---:|---:|---:|---:|---:|---:|")
            service_profile = dict(baseline.config or ()).get("service_profile")
            for name, old in baseline.pages.items():
                new = current.pages[name]
                delta = format_delta(current.throughput(name), baseline.throughput(name))
                if (service_profile == "off" or
                        old.service_us is None or new.service_us is None):
                    service = "— | — | —"
                else:
                    service_delta = format_delta(new.service_us, old.service_us)
                    service = (f"{old.service_us:.1f} | "
                               f"{new.service_us:.1f} | "
                               f"{service_delta}")
                print(
                    f"| {name} | {old.busy_fps:.1f} | {new.busy_fps:.1f} | "
                    f"{delta} | {service} |"
                )
            if baseline.ui_pages and current.ui_pages:
                print(f"\n#### {device} UI-step work (includes viewport snapshots)\n")
                print("| Page | Baseline step us | Current step us | Delta | Baseline steps | Current steps |")
                print("|---|---:|---:|---:|---:|---:|")
                for name, old in baseline.ui_pages.items():
                    new = current.ui_pages[name]
                    delta = format_delta(new.step_us, old.step_us)
                    print(f"| {name} | {old.step_us} | {new.step_us} | {delta} | {old.steps} | {new.steps} |")
            if baseline.cpu_pages and current.cpu_pages and not baseline.workload:
                print(f"\n#### {device} all-core CPU busy\n")
                print("| Page | Baseline CPU busy | Current CPU busy | Change (percentage points) |")
                print("|---|---:|---:|---:|")
                for name, old in baseline.cpu_pages.items():
                    new = current.cpu_pages[name]
                    print(f"| {name} | {old.busy_percent:.2f}% | {new.busy_percent:.2f}% | "
                          f"{new.busy_percent - old.busy_percent:+.2f} |")
            if baseline.transitions:
                print(f"\n#### {device} transition latency\n")
                if "drag cancel" in baseline.transitions:
                    print(cancel_note(dict(baseline.config or ())) + "\n")
                print("| Transition | Count/errors | Baseline p95 us | "
                      "Current p95 us | Delta | Baseline frames | "
                      "Current frames | Current paths S/D/I/T/F |")
                print("|---|---:|---:|---:|---:|---:|---:|---:|")
                for name, old in baseline.transitions.items():
                    new = current.transitions[name]
                    latency_delta = format_delta(new.p95_us, old.p95_us)
                    print(
                        f"| {name} | {new.count}/{new.errors} | "
                        f"{old.p95_us} | {new.p95_us} | "
                        f"{latency_delta} | {old.frames_avg:.1f} | "
                        f"{new.frames_avg:.1f} | "
                        f"{new.snapshot}/{new.direct}/{new.inplace}/"
                        f"{new.streamed}/{new.path_failures} |"
                    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from None
