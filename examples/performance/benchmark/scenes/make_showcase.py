#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
"""Adapt the six unscored showcase pages without editing measurement inputs."""

import json
import sys
from pathlib import Path

PAGES = {"p_vector_eyes", "p_clock", "p_vector_morph", "p_messages", "p_motion", "p_effects"}


def messages(items, size):
    header, avatar, letter, title, status, footer, box, hint, send, arrow, chat = items
    avatar["bg_color"] = chat["outgoing_color"] = "#1D6DCE"
    send["bg_color"] = "#5EADFF"
    arrow["fg_color"] = "#081420"
    if not size:
        return
    pad = max(12, size // 22)
    header["h"] += pad
    footer.update(y=footer["y"] - pad, h=footer["h"] + pad)
    shift = size * 3 // 10 - avatar["x"]
    for obj in (avatar, letter, title, status):
        obj.update(x=obj["x"] + shift, y=obj["y"] + pad)
    for obj in (title, status):
        obj["w"] -= shift
    status["y"] += 2
    inset = size * 4 // 15 - box["x"]
    for obj in (box, hint):
        obj.update(x=obj["x"] + inset, y=obj["y"] - pad, w=obj["w"] - 2 * inset)
    for obj in (send, arrow):
        obj.update(x=obj["x"] - inset, y=obj["y"] - pad)
    side = size // 8
    chat.update(x=side, y=chat["y"] + pad, w=size - 2 * side, h=chat["h"] - 2 * pad)


def adapt(scene):
    w, h = scene["w"], scene["h"]
    round_size = w if w == h and w in (240, 360) else 0
    objects = scene["objects"]
    for index, page in enumerate(objects):
        bind = page.get("bind")
        if bind not in PAGES:
            continue
        items = [obj for obj in objects if obj.get("parent") == index]
        if bind == "p_messages":
            messages(items, round_size)
            continue
        if bind == "p_effects":
            for obj in items[:-4]:
                obj["y"] += (h - 240) // 2
            if round_size == 240:
                # Bring the three top icons and the glass panel inside the dial.
                orb, pulse, flip, _, backdrop, glass, _, _ = items[:-4]
                for obj, x in zip((orb, pulse, flip), (22, 88, 154)):
                    obj.update(x=x, y=35)
                backdrop["x"] -= 4
                glass["x"] -= 4
        if round_size:
            bar, title, category, rule = items[-4:]
            bar["h"] = h // 10 + 3
            rule["y"] = bar["h"]
            category.update(x=0, y=h // 60, w=w, text_align="center")
            title.update(x=0, y=bar["h"] - 15, w=w, text_align="center")
            if bind == "p_motion":
                items[-5]["y"] -= h // 36


def generate(source, output):
    scene = json.loads(source.read_text(encoding="utf-8"))
    adapt(scene)
    # Resolve media relative to the source, even before assets are staged.
    for obj in [scene, *scene["objects"]]:
        for key in ("font", "image", "morph_to", "front", "back"):
            if key in obj:
                obj[key] = str(source.parent / obj[key])
        if "icons" in obj:
            obj["icons"] = [str(source.parent / icon) for icon in obj["icons"]]
    data = (json.dumps(scene, indent=2) + "\n").encode("utf-8")
    if not output.is_file() or output.read_bytes() != data:
        output.write_bytes(data)


if __name__ == "__main__":
    generate(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
