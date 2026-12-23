#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
"""Assemble the one benchmark scene from source fixtures and paced workloads."""
import json
import math
from pathlib import Path
import re
import struct
import sys
import zlib

MANIFEST = Path(__file__).resolve().parents[1] / "main/bench_cases.inc"
SOURCE = MANIFEST.read_text(encoding="utf-8")
CASES = re.findall(r'^APP\((\w+),\s*"([^"]+)",\s*(\d+),\s*"([^"]*)",\s*"([^"]*)"\)',
                   SOURCE, re.M)
ORDER = re.findall(r"^(?:APP|BENCH_CASE)\((\w+),", SOURCE, re.M)
RETIRED = {key.lower() for key in re.findall(r"^RETIRED\((\w+),", SOURCE, re.M)}
BG, PANEL, LINE, WHITE, MUTED = "#071121", "#102139", "#223B55", "#F0F6FF", "#93AEC6"
MINT, BLUE, PEACH, LILAC = "#55EFCA", "#5DAAFF", "#FFB675", "#B19AFF"
ACCENTS = (MINT, BLUE, LILAC, PEACH)


def write(path, data):
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def artwork(directory, side):
    """Small shared textures, independent of screen size and source asset archives."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    def png(name, pixels, mode):
        header = struct.pack(">IIBBBBB", side, side, 8, mode, 0, 0, 0)
        write(directory / name, b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
              chunk(b"IDAT", zlib.compress(pixels, 9)) + chunk(b"IEND", b""))

    orb, cover, mask, rotor = (bytearray() for _ in range(4))
    for y in range(side):
        for row in (orb, cover, mask, rotor):
            row.append(0)
        for x in range(side):
            u, v = (2*x+1)/side - 1, (2*y+1)/side - 1
            r, a = math.hypot(u, v), math.atan2(v, u)
            light = max(0, 1 - math.hypot(u + .32, v + .39))
            rim = math.exp(-90 * (r - .75) ** 2)
            alpha = max(0, min(1, (.8 - r) * 48)) + .26 * math.exp(-11 * abs(r - .8))
            orb.extend(min(255, int(channel)) for channel in (
                25 + 165 * light + 28 * rim, 58 + 149 * light + 87 * rim,
                147 + 80 * light + 60 * rim, 255 * alpha))
            band = (1 + math.sin(14 * v + 3 * math.cos(4 * u + 2 * v))) * .5
            cover.extend((int(35 + 172 * band), int(98 + 94 * (1 - r / 1.5)),
                          int(156 + 95 * (1 - band))))
            # Asymmetric curved vanes make a fixed tilt visibly different
            # from translation. A narrow rim and a polished, offset highlight.
            vane = (a * 7 / math.tau + .52 * r) % 1
            edge = max(0, min(1, (vane - .14) * 12, (1 - vane) * 12))
            metal = .5 + .5 * math.cos(a * 3 - 1 + 4 * r)
            if .84 < r < .94 or r < .22:
                edge = 1
                vane = .5 + .5 * math.cos(85 * r)
            alpha = min(1, max(0, (.95 - r) * 32)) * edge
            shine = vane ** 3 * 165
            color = (28 + 92 * metal + shine, 75 + 123 * vane + shine,
                     190 - 122 * metal + shine)
            rotor.extend(min(255, int(c)) for c in (*color, alpha * 255))
            mask.extend((255, 255, 255, int(255 * alpha)))
    png("satellite.png", orb, 6)
    png("cover.png", cover, 2)
    png("aperture.png", mask, 6)
    png("rotor.png", rotor, 6)


def retained_objects(base, source):
    """Drop retired subtrees and the redundant per-page title bars before packing."""
    objects = base["objects"]
    removed = set()
    for i, obj in enumerate(objects):
        bind = obj.get("bind", "")
        if bind in RETIRED:
            removed.add(i)
        elif bind.startswith("p_") and bind not in ("p_storm", "p_messages"):
            children = [j for j, child in enumerate(objects) if child.get("parent") == i]
            if not objects[children[-3]].get("text", "").startswith(tuple("0123456789")):
                raise ValueError(f"Unexpected title block on {bind}")
            removed.update(children[-4:])
        elif bind == "p_storm":
            for title in objects:
                if title.get("parent") == i and "RENDER STORM" in title.get("text", ""):
                    title["text"] = f"{ORDER.index('P_STORM') + 1:02d} / RENDER STORM"
    result = []
    remap = {-1: -1}
    for i, obj in enumerate(objects):
        parent = obj.get("parent", -1)
        if i in removed or parent in removed:
            removed.add(i)
            continue
        if "parent" in obj:
            obj["parent"] = remap[parent]
        remap[i] = len(result)
        for key in ("image", "morph_to", "front", "back", "font", "alpha_mask"):
            if key in obj:
                obj[key] = str(source.parent / obj[key])
        if "icons" in obj:
            obj["icons"] = [str(source.parent / icon) for icon in obj["icons"]]
        result.append(obj)
    return result


def generate(source, output):
    source = source.resolve()
    base = json.loads(source.read_text(encoding="utf-8"))
    w, h = base["w"], base["h"]
    output.parent.mkdir(parents=True, exist_ok=True)
    wide = w >= 800
    round_screen = w == h and w in (240, 360, 466)
    side = min(96, w//6, h//5) // 2 * 2
    artwork(output.parent, side)
    fonts = next(i for i, obj in enumerate(base["objects"]) if obj.get("bind") == "font_palette")
    palette = [obj["font_size"] for obj in base["objects"] if obj.get("parent") == fonts]
    from make_showcase import adapt
    adapt(base)
    objects = retained_objects(base, source)

    def add(kind, parent, x, y, width, height, **props):
        objects.append(dict(type=kind, parent=parent, x=x, y=y, w=width, h=height, **props))
        return len(objects) - 1

    def label(parent, x, y, width, height, text, size, color=WHITE, align="left", **props):
        return add("label", parent, x, y, width, height, text=text, text_align=align,
                   font_size=min(palette, key=lambda p: abs(p - size)), fg_color=color, **props)

    def rect(parent, x, y, width, height, color, **props):
        return add("rect", parent, x, y, width, height, bg_color=color, **props)

    def moving(name):
        return dict(name=name, dynamic=["x", "y"])

    def axis(value, low, high):
        return {"default": value, "min": low, "max": high}

    pad, top, bottom = w // 24, h // 8, h * 7 // 8
    section = bottom - top
    # All panels use the base scene's existing font sizes, including the HUD.
    for index, (key, title, rate, _, _) in enumerate(CASES):
        name = key.lower()
        p = add("layer", 0, 0, 0, w, h, bind="lab_" + name, hidden=index != 0)
        if key != "CLEAR":
            rect(p, 0, 0, w, h, BG)
        if key == "CLEAR":
            rect(p, 0, 0, w, h, BLUE, bind="wash", bind_target="color")
            continue
        if key == "ORBIT":
            cx, cy = (w * 2 // 3 if wide else w // 2), h // 2
            span = min(w, h*2)
            diameter = min(w, h)
            for i in range(43 if wide else 17):
                r = 1 + i % 3
                rect(p, (cx - w//3) + i * 139 % (w * 2 // 3 - 4), top + i * 97 % section,
                     r, r, "#42678C" if i % 4 else "#89BDD9")
            for d, slope, color in ((4, -.42, "#418CB2"), (6, .42, "#43BAAF")):
                # Draw the tilted tracks as a single static path each.
                points = []
                for n in range(96):
                    a = math.tau * n / 96
                    dx, dy = span // d * math.cos(a), diameter // d * .83 * math.sin(a)
                    points.append(f"{w//3 + .907 * dx - slope * dy:.1f},{section//2 + slope * dx + .907 * dy:.1f}")
                rail = f"orbit{d}.svg"
                write(output.parent / rail, (
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w//3*2} {section}">'
                    f'<path d="M{" L".join(points)} Z" fill="none" stroke="{color}" stroke-width="1.5"/></svg>'
                ).encode())
                add("image", p, cx-w//3, top, w//3*2, section, image=rail, fit="native")
            for radius, color in ((diameter // 7, "#142E51"), (diameter // 8, "#214376")):
                add("shape", p, cx - radius, cy - radius, radius * 2, radius * 2,
                    shape="circle", bg_color=color)
            size = diameter // 5
            add("image", p, cx - size // 2, cy - size // 2, size, size, name="hub",
                image="rotor.png", codec="raw", fit="stretch", rotation=0)
            for i in range(8):
                a = i * math.pi / 2 + (0.45 if i < 4 else 1.14)
                d = 4 if i < 4 else 6
                slope = -.42 if i < 4 else .42
                dx, dy = span // d * math.cos(a), diameter // d * .83 * math.sin(a)
                add("image", p, cx - side//2 + round(.907*dx - slope*dy),
                    cy - side//2 + round(slope*dx + .907*dy), side, side, image="satellite.png",
                    codec="raw", fit="native", scalable=True, min_scale=.4, max_scale=1.0,
                    scale=.75 + .22 * math.sin(a), **moving(f"moon{i}"))
            if wide:
                rect(p, pad, h // 3 - 14, 54, 4, MINT)
                label(p, pad, h // 3, w // 3, h // 8, "Orbit 3D", h // 11)
                label(p, pad, h // 2, w // 3, 34, "08   /   SATELLITES", h // 28, MINT)
                label(p, pad, h // 2 + 40, w // 3, 32, "Position  /  Scale  /  Rotation", h // 32, MUTED)
            else:
                label(p, 0, h//6, w, h//10, "Orbit 3D", diameter//13, WHITE, "center")
        elif key == "MIXER":
            label(p, pad, top, w-2*pad, h//9, "Spectrum", min(w,h)//15, WHITE, "left" if wide else "center")
            if wide:
                label(p, w // 2, top, w // 2 - pad, 57, "24 BANDS     /     STEREO", h // 32, MINT, "right")
            for i in range(5):
                rect(p, pad, h // 3 + i * h // 10, w - 2 * pad, 1, LINE)
            step = (w - 2 * pad) // 24
            for i in range(24):
                height = int(h * (.26 + .14 * math.sin(.63 * i)))
                gap = min(3, step // 6)
                add("rect", p, pad + step * i + gap, axis(h * 3 // 4 - height, h // 4, h * 3 // 4),
                    step - gap*2, axis(height, 1, h // 2), name=f"band{i}", radius=min(5, step//4),
                    bg_color=ACCENTS[i // 6], bg_gradient="#1C375C", gradient_dir="vertical")
            for i, hz in enumerate(("32 Hz", "125", "500", "2k", "8k", "16 kHz")):
                if not round_screen or 0 < i < 5:
                    label(p, pad + i * 4 * step, h * 3 // 4 + 2, step * 4, h//10, hz, min(h//32,w//24), MUTED)
        elif key == "ENERGY":
            r = min(h // 6 if round_screen else h // 4, w // 5)
            cx, cy = w // 4, h // 2
            label(p, w//8 if round_screen else pad, top, w // 2, h//10, "Battery", min(w,h) // 22)
            add("arc", p, cx-r, cy-r, 2*r, 2*r, start_angle=135, sweep=270, value=72,
                thickness=r // 7, bg_color=LINE, fg_color=MINT, bind="soc")
            label(p, cx-r, cy-r//2, 2*r, r*3//4, "72%", r//3, WHITE, "center", bind="charge")
            label(p, cx-r, cy+r//4, 2*r, r//3, "CHARGING", r//7, MINT, "center")
            label(p, w // 2, top, w // 2-pad, h//10, "Power history", min(w,h)//22)
            add("chart", p, w // 2, h // 4, w // 2-pad, h * 2 // 5, name="power",
                min=0, max=100, grid_lines=4, bg_color=PANEL, radius=12,
                series=[dict(name=n, color=c, points=[round(50 + 25 * math.sin(i*.19 + j*2)
                                                            + 12 * math.cos(i*.57)) for i in range(48 if w == 240 else 60)])
                        for j, (n, c) in enumerate((("solar", MINT), ("load", PEACH)))])
            for i, (caption, color) in enumerate((("SOLAR", MINT), ("LOAD", PEACH))):
                x = (w//4 if round_screen else w//2) + i*w//4
                label(p, x, h*2//3, w//4, h//12, caption, min(16,w//25), color)
                label(p, x, h*3//4, w//4, h//9, "3.2 kW", min(32,w//22), bind=f"kw{i}")
        elif key in ("SCROLL", "READER"):
            clip = add("container", p, pad, top, w-2*pad, section, clip_children=True, bg_color=BG)
            feed = add("container", clip, 0, 0, w-2*pad, section*4, bg_color=BG, **moving(name + "_feed"))
            if key == "READER":
                label(feed, 0, 0, w-2*pad, section*4,
                      ("A field guide to the night sky\n\n"
                       "From the observatory, each point of light traces a path around the pole. "
                       "A long exposure reveals motion that is invisible to the naked eye. "
                       "Look east before sunrise to see the first planets climb above the horizon.\n\n") * 9,
                      h // 24)
            else:
                for i in range(24):
                    cw, ch = (w-2*pad)//2, section//3
                    x, y = i % 2 * cw, i // 2 * ch
                    rect(feed, x, y, cw-12, ch-10, PANEL, radius=15)
                    inset = min(20, cw//14)
                    label(feed, x+inset, y+ch//20, cw-2*inset-12, ch//3, f"Channel  {i+1:02}", min(18,cw//10), MUTED)
                    level = 26 + (i * 17) % 74
                    label(feed, x+inset, y+ch//3, cw//2, ch//2, f"{level}%", min(32,cw//8))
                    add("progress", feed, x+cw//2, y+ch//2, cw//2-inset-12, min(10,ch//10), value=level,
                        fg_color=ACCENTS[i % 4], bg_color=LINE, radius=5)
        elif key in ("LIVE", "CACHED"):
            sw, sh = (160, 120) if wide else (40, 30)
            panel = min(90, h//5)
            label(p, pad, top, w-2*pad, h//9, "Signal   /   Live" if key == "LIVE" else "Signal   /   Cached",
                  min(32,w//16), WHITE, "center")
            for channel, color in enumerate((MINT, PEACH)):
                x = (1 + 2 * channel) * w // 4
                rect(p, x-w//5, h//2-panel, w*2//5, 2*panel, PANEL, radius=16)
                rect(p, x-w//5+14, h//2, w*2//5-28, 2, color)
                # Same native placeholder as the wallpaper; no separate large texture.
                add("image", p, x-sw//2, h//2-sh//2, sw, sh, image=str(source.parent / "bench_industrial.png"),
                    canvas="push", bind=f"{name}_surface{channel}", codec="raw", fit="stretch",
                    opacity=192, **moving(f"{name}_group{channel}"))
                label(p, x-w//5, h//2+panel, w*2//5, h//10, f"CHANNEL   0{channel+1}", min(18,w//25), color, "center")
        elif key == "PAN":
            panel = add("layer", p, 0, 0, w+160, h+120, **moving("pan_wall"))
            for y in range(0, h+120, 120):
                for x in range(0, w+160, 160):
                    add("image", panel, x, y, 160, 120, image=str(source.parent / "bench_industrial.png"),
                        codec="raw", fit="stretch")
        elif key in ("SINGLE", "TILES", "BLEND"):
            cols = 1 if key == "SINGLE" else 3
            for i in range(cols * cols):
                cw, ch = (w-2*pad)//3, section//3
                x, y = (1, 1) if cols == 1 else (i % 3, i // 3)
                rect(p, pad+x*cw, top+y*ch, cw-10, ch-10, ACCENTS[i % 4],
                     bind=f"{name}{i}", bind_target="color", opacity=128 if key == "BLEND" else 255)
        elif key in ("RGB", "ARGB", "TILT", "RGB_OPA", "ARGB_OPA", "MASK"):
            for i in range(8):
                x, y = (2*(i % 4)+1)*w//8-side//2, (3+2*(i//4))*h//8-side//2
                tile = add("layer", p, x, y, side, side, **moving(f"{name}{i}"))
                opts = {}
                if key == "TILT":
                    opts["rotation"] = (23+41*i) % 360
                if key == "MASK":
                    opts["alpha_mask"] = "aperture.png"
                # Fixed 1:1 raster geometry keeps opacity on the blit command.
                # image_opacity would bake it into the texture instead.
                if key in ("RGB_OPA", "ARGB_OPA"):
                    opts["opacity"] = 48 + i * 28
                add("image", tile, 0, 0, side, side, codec="raw", fit="stretch",
                    image="rotor.png" if key in ("ARGB", "TILT", "ARGB_OPA") else "cover.png", **opts)
        elif key == "LABELS":
            for i in range(8):
                y = top + i * section // 8
                rect(p, pad, y, w-2*pad, 1, LINE)
                label(p, pad, y+2, w//4, section//8-4, f"EXP {31+i}", min(18,w//25), MUTED)
                label(p, w//3, y+2, w//3, section//8-4, "00:00.00", min(24,w//22), bind=f"time{i}")
                label(p, 2*w//3, y+2, w//3-pad, section//8-4, "ON TIME", min(18,w//25), MINT, "right", bind=f"state{i}")
        elif key == "DIALS":
            size = min(section//2-14, w//3-6)
            for i in range(6):
                x, y = (1+2*(i % 3))*w//6 - size//2, top + i//3 * section//2
                add("arc", p, x, y, size, size, start_angle=135, sweep=270, value=20+i*12,
                    thickness=size//11, bg_color=LINE, fg_color=ACCENTS[i % 4], bind=f"dial{i}")
                label(p, x, y+size//3, size, size//3, f"Z0{i+1}", 20, WHITE, "center")
        elif key in ("CARDS", "OVERLAY", "OPACITY"):
            alpha = 128 if key == "OPACITY" else 255
            for i in range(6):
                cw, ch = (w-2*pad)//3, section//2
                card = add("container", p, pad + i%3*cw, top + i//3*ch, cw-cw//12, ch*4//5,
                           bg_color=PANEL, opacity=alpha, radius=16, **moving(f"{name}{i}"))
                label(card, cw//12, ch//20, cw*4//5, ch//4, f"ZONE 0{i+1}", min(18,cw//8), ACCENTS[i%4], opacity=alpha)
                label(card, cw//12, ch//3, cw*4//5, ch//3, f"{20+i}.5 C", min(38,cw//6), opacity=alpha)
                rect(card, cw//12, ch*7//10, cw//3+i*cw//20, max(2,ch//36), ACCENTS[i%4], opacity=alpha)
            if key == "OVERLAY":
                rect(p, 0, 0, w, h, LILAC, opacity=96, bind="veil", bind_target="color")
        else:
            raise ValueError(key)

    header = min(w,h)//11
    hud = add("layer", 0, 0, 0, w, header+3, bind="app_hud")
    rect(hud, 0, 0, w, header, "#0C1A2E")
    if round_screen:
        label(hud, 0, 0, w, header//2, f"01/{len(ORDER)}", w//35, MINT, "center", bind="app_index")
        label(hud, 0, header//2, w, header//2, "Orbit", w//26, WHITE, "center", bind="app_title")
    else:
        label(hud, pad, 0, w//4, header, "ESP-GSP", header//2, MINT)
        label(hud, w//4, 0, w//2, header, "Orbit", header//2, WHITE, "center", bind="app_title")
        label(hud, w*3//4, 0, w//4-pad, header, f"01/{len(ORDER)}", header//2, MUTED, "right", bind="app_index")
    add("progress", hud, 0, header, w, 3, min=0, max=len(ORDER), value=1, bind="app_step",
        bg_color=LINE, fg_color=MINT)
    footer = add("layer", 0, 0, bottom, w, header, bind="app_footer")
    label(footer, pad, 0, w-2*pad, header, "WARM UP / 60 Hz", header//2,
          MINT, "center", bind="app_stats")
    base.update(font=str(source.parent/base["font"]), objects=objects,
                font_charset="".join(chr(i) for i in range(32, 127)))
    write(output, (json.dumps(base, indent=2) + "\n").encode())


if __name__ == "__main__":
    generate(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
