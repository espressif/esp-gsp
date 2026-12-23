#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

"""Push a deployable UI bundle to a running device_live_reload example."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import serial

C3_PREVIEW_MAX_BYTES = 32 * 1024
MAX_BUNDLE_BYTES = 2 * 1024 * 1024


def wait_for(port, *expected, prefixes=(), timeout=10):
    description = " or ".join(item.decode().strip() for item in (*expected, *prefixes))
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        port.timeout = remaining
        line = port.read_until(size=256).strip()
        if line in expected or (prefixes and line.startswith(prefixes)):
            return line
        if line.startswith(b"ERR display "):
            raise ValueError(f"{line.decode(errors='replace')}. Check the logical width, height "
                             "and pixel format of every scene against the built-in preview.")
        if line.startswith(b"ERR ") or (
            not prefixes and b"READY" not in expected and line.startswith((b"FRAME ", b"TRANSFER "))
        ):
            raise ValueError(f"Expected {description}, received {line.decode(errors='replace')}")
    raise TimeoutError(f"Timed out waiting for {description}")


@contextmanager
def open_port(name, uart):
    if not uart:
        with serial.Serial(name, write_timeout=30) as port:
            yield port
        return

    # A CP2102N can assert both lines on open. Releasing DTR first pulses
    # reset on ESP auto-program circuits, losing the running preview.
    port = serial.Serial(baudrate=460800, write_timeout=30)
    port.dtr = True
    port.rts = False
    port.port = name
    with port:
        port.dtr = False  # RTS is already inactive.
        yield port


def check_device_capacity(port, size, *, uart=False):
    port.write(b"CAPS\n")
    # Firmware predating CAPS normally replies ERR command. The PUSH size
    # check on that firmware still runs before any binary bytes are sent.
    try:
        line = wait_for(port, b"ERR command", prefixes=(b"CAPS ",), timeout=1)
    except TimeoutError:
        if uart:
            raise ValueError("No CAPS reply. Check the UART0 port and running firmware.") from None
        return
    if line == b"ERR command":
        if uart:
            raise ValueError("UART0 firmware must support CAPS")
        return
    limit = line[len(b"CAPS "):]
    if not limit.isdigit() or not 0 < int(limit) <= MAX_BUNDLE_BYTES:
        raise ValueError("Invalid receive limit in device CAPS reply")
    if size > int(limit):
        raise ValueError(f"Bundle is {size} bytes, device upload limit is {int(limit)} bytes")


def check_c3_preview(report, bundle_size, reference):
    callbacks = report.get("callbacks")
    if (report.get("object") != "counter" or report.get("expected_callback") != "count_tap" or
            not isinstance(callbacks, list) or not any(
                isinstance(event, dict) and event.get("callback") == "count_tap" for event in callbacks)):
        raise ValueError("C3 preview requires a verified counter tap and count_tap callback")

    visual = report.get("visual")
    if (not isinstance(visual, dict) or visual.get("matched") is not True or
            (visual.get("width"), visual.get("height")) != (240, 240) or
            visual.get("allow_changes") != [] or visual.get("checked_pixels") != 240 * 240 or
            visual.get("changed_outside_allowed") != 0):
        raise ValueError("C3 preview requires a full-frame 240x240 comparison with no pixel changes")
    approved = visual.get("reference")
    if not isinstance(approved, dict) or approved.get("sha256") != sha256(reference.read_bytes()).hexdigest():
        raise ValueError("The preview comparison used a different reference PNG")

    budget = report.get("bundle_budget")
    if (not isinstance(budget, dict) or budget.get("within_budget") is not True or
            budget.get("limit_bytes") != C3_PREVIEW_MAX_BYTES or
            budget.get("used_bytes") != bundle_size or bundle_size > C3_PREVIEW_MAX_BYTES):
        raise ValueError("C3 preview requires a passing 32 KiB budget check for the verified Bundle")


def main():
    argv = sys.argv[1:]
    verified = argv[:1] == ["verified"]
    parser = argparse.ArgumentParser(description=__doc__)
    if verified:
        parser.prog += " verified"
    parser.add_argument("--port", required=True, help="native USB Serial/JTAG port or UART0 bridge")
    parser.add_argument("--uart", action="store_true", help="ESP32-UART0 via CP2102N at 460800 baud")
    parser.add_argument("--verify-report", type=Path, required=verified,
                        help="require the exact Bundle from a successful gsp_verify_interaction JSON report")
    if verified:
        parser.add_argument("--c3-preview-reference", type=Path,
                            help="also require the C3 sample's approved PNG, counter tap and 32 KiB budget")
    parser.add_argument("bundle", type=Path, help="UI package built with gspc pack --deployable")
    args = parser.parse_args(argv[1:] if verified else argv)

    with args.bundle.open("rb") as file:
        data = file.read(MAX_BUNDLE_BYTES + 1)
    if len(data) > MAX_BUNDLE_BYTES:
        raise ValueError("The example accepts bundles up to 2 MiB")
    if len(data) < 32 or data[:4] != b"GSPB" or int.from_bytes(data[8:12], "little") != len(data):
        raise ValueError("Expected a complete .gspb file")
    if args.verify_report is not None:
        report = json.loads(args.verify_report.read_text(encoding="utf-8"))
        if (not isinstance(report, dict) or report.get("status") != "ok" or
                report.get("target_verified") is not True):
            raise ValueError("Expected a successful gsp_verify_interaction report with a verified target")
        if report.get("bundle_sha256") != sha256(data).hexdigest():
            raise ValueError("Bundle SHA256 does not match the verified interaction report")
        if verified and args.c3_preview_reference is not None:
            check_c3_preview(report, len(data), args.c3_preview_reference)
    # content_id in the common file header (formats/gsp_format.yaml).
    content_id = int.from_bytes(data[24:28], "little")
    package_id = f"{content_id:08x}".encode("ascii")

    with open_port(args.port, args.uart) as port:
        check_device_capacity(port, len(data), uart=args.uart)
        port.write(f"PUSH {len(data)}\n".encode("ascii"))
        wait_for(port, b"READY")
        port.write(data)
        receipt = wait_for(port, b"FRAME " + package_id, b"TRANSFER " + package_id)
    print(receipt.decode("ascii"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
