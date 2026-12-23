#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
"""Derive the optional split and rolling readouts from the original scene."""
import argparse
import json
import os
from pathlib import Path


def readout(value, mode):
    # Ubuntu Light's tabular numerals occupy 41 px at this scene's 72 px size.
    base = {key: value[key] for key in ("type", "h", "font_size", "fg_color",
                                         "text_align", "font_charset", "font")}
    for i, (x, digit) in enumerate(zip((49, 90, 149), value["text"].replace(".", ""))):
        name = f"digit_{i}"
        parent, y = value["parent_name"], value["y"]
        if mode == "roll":
            # The unit label starts 8 px inside the bottom of the 90 px digit box.
            # Clip the moving glyphs there without changing their final baseline.
            yield {"type": "container", "name": name, "parent_name": parent,
                   "x": x, "y": y, "w": 41, "h": value["h"] - 8, "clip_children": True}
            parent, x = name, 0
            height = value["h"]
            y = {"default": 0, "min": -height, "max": height}
            back = {**y, "default": height}
            yield {**base, "name": f"{name}_1", "bind": f"{name}_1",
                   "parent_name": parent, "text": digit, "x": x, "y": back, "w": 41}
        yield {**base, "name": f"{name}_0", "bind": f"{name}_0",
               "parent_name": parent, "text": digit, "x": x, "y": y, "w": 41}
    yield {**base, "name": "digit_separator", "parent_name": value["parent_name"],
           "text": ".", "x": 131, "y": value["y"], "w": 18}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("split", "roll"))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    scene = json.loads(args.source.read_text(encoding="utf-8"))
    objects = scene["objects"]
    value_index = next(i for i, obj in enumerate(objects) if obj.get("name") == "value")
    objects[value_index:value_index + 1] = list(readout(objects[value_index], args.mode))
    # Write into the build directory while resolving assets against the source.
    base = args.output.parent.resolve()
    for obj in [scene, *objects]:
        for key in ("font", "image"):
            if key in obj:
                asset = (args.source.parent / obj[key]).resolve()
                try:
                    asset = Path(os.path.relpath(asset, base))
                except ValueError:
                    pass  # Windows paths on different volumes must stay absolute.
                obj[key] = asset.as_posix()
    args.output.write_text(json.dumps(scene, indent=2) + "\n", encoding="utf-8")
