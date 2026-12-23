# Hardware benchmark tools

Use Python 3.10+ from this directory. The current benchmark logs protocol 32.
The analysis tools run offline and also read protocol 31. Compare logs from
the same protocol, board and configuration.

- One complete run: `python3 app_report.py boot.log > cases.csv`
- Two builds: `python3 compare_logs.py --pair board a.log b.log --details`
- Multiple boots: [compare repeated runs](#screen-repeated-builds-before-publication).
- To collect new logs, see [serial capture](../README.md#capture-a-board-matrix).
  `capture_matrix.py` requires pyserial and resets the selected devices.


## Screen repeated builds before publication

Capture from boot through `bench: measurement end` and run
`python3 app_report.py boot.log > cases.csv` for all 68 cases. Keep the ELF
prefix, ESP-IDF version and CPU clock lines. The CSV command accepts protocols
31 and 32. Protocol 31 keeps its original 39 columns. Archived protocol 30
logs can still be compared separately. Neither comparison tool mixes protocols.
The report rejects missing or duplicate cases, invalid CPU windows, missing
driver activity, commit count disagreements and incomplete accounting of scheduled updates. Compare
the same panel, clocks and input bundle. Verify physical board identity
separately; the serial log alone is insufficient.

For non-paced cases, `work_units` in the CSV and per-run JSON reports
activity specific to each case. It is not a common score. For example,
`P_QOI` counts published replacements, not just accepted submissions or
grid repaints. A missing publication invalidates the case. Paced rows
instead report `updates`, `skipped` and `commits`.

The FPS denominator is the actual measured microsecond interval. The CPU
denominator is that interval times the number of cores. P95 uses nearest
rank over **all N−1 consecutive successful commit intervals** in each
application window. A late interval exceeds 1.5 target periods; skipped
driver slots are counted separately. Neither measures optical refresh.
Do not average paced cases together or combine them with stress-page FPS.
Flag a 5% P95 increase or a 2 percentage point late-interval increase for
review. Missed target rates and skipped updates are reasons to investigate,
not matched-rate CPU wins. Use three or more independent boots per build.

Protocol 32 keeps `applications=v2` and the same 68 cases. It requires
`cancel_timing=visual_end cadence=v1` at startup. Each of the 23 `bench: paced`
records must be immediately followed by exactly one matching line, for example:

```text
bench: cadence case=CACHED unchanged=27 p50_gap_us=16700 max_late_run=2 max_skip_run=0
```

The CSV and per-run JSON (`groups.A[].cases` and `groups.B[].cases`) retain
actual wall FPS, commits, late counts and percentages. The cadence table in
`compare_logs.py --pair board a.log b.log` and the repeat report shows
per-group medians of the following per-run measurements:

- `slot_execution_pct` = 100 × `updates / (updates + skipped)`. A scheduled
  update can run without causing a commit.
- Only `CACHED`, `SCROLL`, `READER`, `CARDS` and `OPACITY` count updates where
  all integer positions stayed fixed (`unchanged`). `position_changes` =
  `updates - unchanged` must be positive. `commits_per_change_pct` =
  100 × `commits / position_changes`. Values above 100% are retained and marked
  (`commits_exceed_changes`, `*` in the table), not treated as efficiency gains.
  Other paced cases log a zero placeholder for `unchanged`; their change
  counts and ratios are unavailable. These counters do not verify pixel changes.
- `p50_commit_gap_us` is the nearest-rank median. `p95_minus_p50_us` is the
  difference between P95 and P50 in the same run. `max_late_run` counts the
  longest sequence of late commit intervals. `max_skip_run` counts the longest
  sequence of missed slots, including leading and trailing slots.

For these five position cases, the repeat target check allows for repeated
coordinates: it checks 95% of the target rate scaled by `position_changes /
updates`. Skipped slots still trigger review. Different position counts across
boots trigger a workload review, not a performance verdict. The report keeps
the raw deltas and `--fail-on-review` exits 1. Older protocols omit cadence data.

Use `compare_repeats.py` for one board and one protocol 31 or 32 workload (full suite
or soak). Retain the complete boot log through the first `measurement end`.
Collect independent boots on the same device, alternating builds A and B.
Keep the SDK, clocks, panel, workload and instrumentation fixed. Omit
`--candidate` for an A/A noise check.

```sh
python3 -B compare_repeats.py --baseline a1.log a2.log a3.log \
  --candidate b1.log b2.log b3.log --json repeat.json > repeat.md
```

The tool reuses `compare_logs.py` validation and checks the logged configuration,
boot identity within each build, case order, dwell and optional Presenter data.
It rejects unequal group sizes and repeated sets of exact case counters,
including CPU window timestamps. Formatting and extra diagnostics do not
make a log independent. Two real boots can also produce identical counters.
If this happens, keep both captures and their flash records, report the
collision and repeat a full comparison block. Never edit a log to pass.
The JSON retains log digests, per-run values and the recorded configuration.
Keep separate records of board identity, firmware hashes and acquisition order.

For a continuous run, retain the boot log, one warm-up and all numbered
laps. Stop after the last `bench: measurement end`, before the next case.
This mode checks each lap, its sequence number, and the CPU timestamps
across laps. The JSON separates time in case windows (`measured_us`) from
the span including gaps and result pages (`span_us`). Count this as one
boot when assessing repeatability.

```sh
python3 -B compare_repeats.py --continuous long-run.log --json laps.json > laps.md
```

For a separate row-count experiment, pass `--drawbuf-study` with both
groups. Each group must keep its own configuration fixed. Only requested
and resolved row counts may change across groups. Both startup logs must
show different actual heights, the same buffer count and the same memory
preference. Both builds may request automatic rows. A nonzero request
must match the actual height. Keep these
results separate from equal-configuration release comparisons.

To compare one and two buffers with the same nominal pixel capacity, use
`--drawbuf-split` instead. For example, use 16 rows × 2 buffers and 32 rows × 1.
The tool requires matching total rows, memory preference and other settings,
and verifies explicit requests against startup logs. The largest required
allocation and worker stack can still change. Keep these measurements separate
from release comparisons at identical settings.

CPU time per submitted frame sums adjusted non-idle time across all cores
and divides by the submitted frame count in each run. The summary shows
the median across boots. This includes other system activity and can exceed
wall time when cores run concurrently.

For transitions, compare completed transitions and frames per completion
alongside wall FPS and latency. The table sums transition frames and
completions across runs before dividing. Each run contributes at most its
last 16 completions to its latency window. The P95 comparison uses the
median of per-run P95 values. Through protocol 31, `drag cancel` measures only
release handling, **not** return animation duration. Samples without a visual
frame still count toward that historical latency window. Protocol 32 measures
release through the display backend's `gsp_transition_cancel` return, not
physical scanout. It requires `no_visual=0` and `frames >= count`. Use
`compare_logs.py --details` for transition comparisons.
Fewer submitted frames can accompany a faster transition.
Inspect a trace before classifying any frame as redundant.

With at least three boots per build, review a median wall FPS decrease of 3%,
all-core CPU increase of 2 percentage points, or a 5% increase in CPU time
per submitted frame or transition P95. Check CPU time per frame for individual
cases even if overall utilization is flat. A stalled pipeline can keep the
cores busy while submitting fewer frames.
A spread (maximum minus minimum) at or above the same threshold in either
build triggers a noise warning. Relative changes and spreads use the A median.
These are screening rules, not confidence intervals. With fewer boots the
report is descriptive only. `--fail-on-review` exits 1 for insufficient repeats
or review flags, including Presenter timeouts. Invalid evidence exits 2.

Transition percentiles are not frame latency. Optional `present_metrics=on` records
retain successful commit samples, buffer waits and scanout counters separately.
Neither VSYNC supply misses nor submitted frames measure optical frame loss.
Neither protocol 31 nor 32 has a per-case frame P99 or Flash measurement.

