#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

"""Push a deployable UI bundle to a running device_live_reload example."""

import argparse
from pathlib import Path
import sys
import time

import serial


def wait_for(port, *expected):
    description = " or ".join(item.decode() for item in expected)
    deadline = time.monotonic() + 10
    while (remaining := deadline - time.monotonic()) > 0:
        port.timeout = remaining
        line = port.read_until(size=256).strip()
        if line in expected:
            return line
        if line.startswith(b"ERR ") or (
            b"READY" not in expected and line.startswith((b"FRAME ", b"TRANSFER "))
        ):
            raise ValueError(f"Expected {description}, received {line.decode(errors='replace')}")
    raise TimeoutError(f"Timed out waiting for {description}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="native USB Serial/JTAG port")
    parser.add_argument("bundle", type=Path, help="UI package built with gspc pack --deployable")
    args = parser.parse_args()

    with args.bundle.open("rb") as file:
        data = file.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise ValueError("The example accepts bundles up to 2 MiB")
    if len(data) < 32 or data[:4] != b"GSPB" or int.from_bytes(data[8:12], "little") != len(data):
        raise ValueError("Expected a complete .gspb file")
    # content_id in the common file header (formats/gsp_format.yaml).
    content_id = int.from_bytes(data[24:28], "little")
    package_id = f"{content_id:08x}".encode("ascii")

    # Leave DTR and RTS at their defaults to avoid a USB Serial/JTAG reset.
    with serial.Serial(args.port, write_timeout=30) as port:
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
