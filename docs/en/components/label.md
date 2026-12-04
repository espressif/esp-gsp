# Label (`gsp_label`)

Static or runtime-bound UTF-8 text with alignment and overflow control.

## When to use

Use it for captions, status text and values supplied by the application.

## Local interactive preview

First [set up the commands from the compatibility guide](../reference/compatibility.md#tool-commands), then run from an unpacked component or public repository root with `gspc` and `gsp_sim_host`:

```sh
mkdir -p gsp-out/widget-preview
gspc pack \
  examples/usage/widgets/label/label.json \
  --deployable -o gsp-out/widget-preview/label.gspb
gsp_sim_host \
  --bundle gsp-out/widget-preview/label.gspb --frames 0
```

These commands compile the example and open it in the ESP-GSP simulator browser preview.

## Runtime behavior

The content is compiled into the scene. It can receive pointer actions and use bindings or generated runtime setters.

Static text preserves LF, CRLF and blank lines. Font metrics determine the line height. By default, dynamic multiline text uses `text_align: left`, `overflow: clip`, and a box at least two font line heights tall. Run `gspc diagnose scene.json` before packing: alignment and overflow errors identify the field to change, and height errors report the required pixels.

Set `text_wrap: true` to opt into top-aligned multiline layout with per-line
`text_align: left`, `center` or `right`. Alignment excludes the spaces consumed
at an automatic line break. With `overflow: ellipsis`, the last visible line
ends in U+2026 if another line remains or a glyph on the final line is wider
than the box. Only complete font lines fit in the box.
Include `…` in an explicit `font_charset` when using ellipsis. If the glyph is
unavailable or wider than the box, text is clipped without an ellipsis.
Compiled defaults and runtime updates use the same layout for bound labels,
widgets and List rows. Leaving `text_wrap` disabled preserves the existing
layout rules. The option requires compiler and runtime support for GSB 2.23
and cannot be combined with `input: true`.

Text changes within the baked character set need no FreeType engine. Include known runtime vocabulary with `font_charset` or `font_charset_file`. Missing characters need an explicitly supplied dynamic font. A font with CFF outlines baked into GFB does not require runtime CFF support; using that raw font for fallback does. See [font paths and lifetime](../guide/external-assets.md#fonts-on-sd).

If application code must read or update an object, give it a stable `name`. GSPC then generates the typed functions listed below.

## Example scene

```json
{"screen":"widget_label","w":480,"h":320,"screen_bg":"#101827","font":"../../../common/fonts/DejaVuSans.ttf","objects":[{"type":"label","parent":-1,"name":"heading","x":40,"y":42,"w":400,"h":42,"text":"ESP-GSP Label","font_size":30,"fg_color":"#F8FAFC"},{"type":"label","parent":-1,"x":40,"y":105,"w":400,"h":44,"text":"Labels support UTF-8 text, alignment, colors and runtime-bound content.","font_size":17,"fg_color":"#A9B8CC"},{"type":"label","parent":-1,"x":40,"y":164,"w":400,"h":34,"text":"Centered text","text_align":"center","font_size":18,"bg_color":"#172235","fg_color":"#7DD3FC","radius":8},{"type":"label","parent":-1,"x":40,"y":208,"w":210,"h":28,"text":"Long text clips at the boundary","overflow":"ellipsis","fg_color":"#94A3B8"},{"type":"label","name":"status","bind":"status","x":40,"y":244,"w":400,"h":60,"font_size":17,"text_align":"left","overflow":"clip","fg_color":"#7DD3FC","text":"Dynamic text\nTwo aligned lines","font_charset":" ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,!?"}]}
```

The canonical example is [`label.json`](../../../examples/usage/widgets/label/label.json). Copy any relative assets referenced by the scene with it.

## Generated C API

```c
const gsp_component_directory_t *const * gsp_label_docs_component_directories(uint16_t *out_count)
esp_err_t gsp_widget_label_heading_get_effective_visible(esp_gsp_handle_t gsp, bool *out_visible)
esp_err_t gsp_widget_label_heading_get_info(esp_gsp_handle_t gsp, esp_gsp_component_info_t *out_info)
esp_err_t gsp_widget_label_status_get_effective_visible(esp_gsp_handle_t gsp, bool *out_visible)
esp_err_t gsp_widget_label_status_get_info(esp_gsp_handle_t gsp, esp_gsp_component_info_t *out_info)
esp_err_t gsp_widget_label_status_set_text( esp_gsp_handle_t gsp, const char *text)
esp_gsp_config_t gsp_label_docs_config(void)
size_t gsp_label_docs_dynamic_image_slots(void)
```

These signatures come from the actual compiler output for this JSON.

## Fields in this example

| Field | Type | Required | Default / range | Dynamic | Compiler definition |
|---|---|---:|---|---:|---|
| `type` | `string` | yes | — | — | widget type |
| `parent` | `int` | yes | default -1; -1…65534 | — | parent object index (-1 = screen root) |
| `x` | `int` | yes | default 0; -32768…32767 | scene: yes; template: — | x relative to parent |
| `y` | `int` | yes | default 0; -32768…32767 | scene: yes; template: — | y relative to parent |
| `w` | `int` | yes | 0…65535 | scene: —; template: — | width in px |
| `h` | `int` | yes | 0…65535 | scene: —; template: — | height in px |
| `name` | `identifier` | — | — | — | stable component name; generates GSP_OBJ_KEY_&lt;NAME&gt; |
| `fg_color` | `color` | — | default #FFFFFF | — | foreground color (text/knob/line/mark per type) |
| `bg_color` | `color` | — | — | yes | background/fill color (#RRGGBB or #RRGGBBAA) |
| `radius` | `int` | — | default 0; 0…65535 | scene: —; template: — | corner radius in px |
| `text` | `string` | — | — | yes | static text content (UTF-8) |
| `text_align` | `enum` | — | `left`, `center`, `right` | — | text alignment |
| `overflow` | `enum` | — | default clip; `clip`, `ellipsis` | — | text overflow (ellipsis applies to the last visible line when text_wrap is enabled) |
| `font_size` | `int` | — | 1…255 | — | per-object font pixel size |
| `font_charset` | `string` | — | — | — | glyphs available to runtime-bound text; static text is added automatically |
| `bind` | `identifier` | — | — | — | public state name; generates GSP_BIND_&lt;NAME&gt; |

<details>
<summary>Show other fields supported by this Widget</summary>

| Field | Type | Required | Default / range | Dynamic | Compiler definition |
|---|---|---:|---|---:|---|
| `min_width` | `int` | — | 0…65535 | — | compile-time minimum width in px |
| `max_width` | `int` | — | 0…65535 | — | compile-time maximum width in px |
| `min_height` | `int` | — | 0…65535 | — | compile-time minimum height in px |
| `max_height` | `int` | — | 0…65535 | — | compile-time maximum height in px |
| `layout` | `enum` | — | `row`, `column`, `grid` | — | child auto-layout: row/column/grid |
| `layout_wrap` | `bool` | — | default `false` | — | wrap row/column children into additional lines |
| `grid_columns` | `int` | — | 1…65535 | — | equal-width column count for grid layout |
| `grid_column_span` | `int` | — | default 1; 1…65535 | — | column span in the parent grid layout |
| `gap` | `int` | — | default 0; 0…4096 | — | auto-layout gap in px |
| `padding` | `int` | — | default 0; 0…4096 | — | auto-layout padding in px |
| `padding_left` | `int` | — | 0…4096 | — | row layout: leading padding override |
| `padding_right` | `int` | — | 0…4096 | — | row layout: trailing padding override |
| `padding_top` | `int` | — | 0…4096 | — | column layout: leading padding override |
| `padding_bottom` | `int` | — | 0…4096 | — | column layout: trailing padding override |
| `grow` | `int` | — | default 0; 0…100 | — | auto-layout grow weight |
| `margin` | `int` | — | default 0; 0…4096 | — | auto-layout space on both child sides |
| `margin_left` | `int` | — | 0…4096 | — | auto-layout leading margin on the x axis |
| `margin_right` | `int` | — | 0…4096 | — | auto-layout trailing margin on the x axis |
| `margin_top` | `int` | — | 0…4096 | — | auto-layout leading margin on the y axis |
| `margin_bottom` | `int` | — | 0…4096 | — | auto-layout trailing margin on the y axis |
| `align_main` | `enum` | — | `start`, `center`, `end`, `space_between` | — | auto-layout main-axis placement |
| `align_cross` | `enum` | — | `start`, `center`, `end`, `stretch` | — | auto-layout cross-axis placement |
| `dynamic_reflow` | `bool` | — | default `false` | — | promote direct named layout children to runtime-positioned and emit gsp_&lt;stem&gt;_&lt;name&gt;_reflow[_ex]() and _scroll_attach/_scroll_reflow() |
| `scrollable` | `bool` | — | default `false` | — | enable built-in drag-scroll helpers on dynamic_reflow containers (implies clip_children: true) |
| `scroll` | `enum` | — | default none; `none`, `vertical`, `horizontal`, `auto` | — | shorthand to enable built-in drag-scroll on dynamic_reflow containers (implies clip_children: true) |
| `hidden` | `bool` | — | default `false` | yes | start hidden (show via actions or set_visible) |
| `opacity` | `int` | — | default 255; 0…255 | scene: —; template: — | 0-255 blend opacity |
| `bg_gradient` | `color` | — | — | — | second gradient stop (with bg_color) |
| `gradient_dir` | `enum` | — | default vertical; `vertical`, `horizontal` | — | gradient direction |
| `shadow_color` | `color` | — | — | — | static hard-shadow color |
| `shadow_opacity` | `int` | — | default 96; 0…255 | — | static hard-shadow opacity |
| `shadow_offset_x` | `int` | — | -32768…32767 | — | static hard-shadow x offset |
| `shadow_offset_y` | `int` | — | -32768…32767 | — | static hard-shadow y offset |
| `shadow_spread` | `int` | — | 0…4096 | — | static hard-shadow spread in px |
| `shadow_radius` | `int` | — | 0…65535 | — | static hard-shadow corner radius |
| `bg_opacity` | `int` | — | default 255; 0…255 | — | background-only opacity; multiplied by opacity and color alpha |
| `border_color` | `color` | — | — | — | border stroke color |
| `border_width` | `int` | — | 0…65535 | — | border stroke width (needs border_color) |
| `border_opacity` | `int` | — | default 255; 0…255 | — | border stroke opacity |
| `outline_color` | `color` | — | — | — | outside outline color |
| `outline_width` | `int` | — | default 0; 0…65535 | — | outside outline width |
| `outline_opacity` | `int` | — | default 255; 0…255 | — | outside outline opacity |
| `outline_pad` | `int` | — | default 0; 0…4096 | — | gap between the element and its outline |
| `border_side` | `enum` | — | default all; `all`, `none`, `top`, `bottom`, `left`, `right`, `horizontal`, `vertical` | — | inside border selection; partial sides require static rectangular geometry |
| `text_line_space` | `int` | — | default 0; 0…4096 | — | extra spacing between static text rows in px |
| `text_vertical_align` | `enum` | — | default auto; `auto`, `top`, `center`, `bottom` | — | static text block placement; auto preserves single-line center and multiline top |
| `font` | `path` | — | — | — | per-object TTF/OTF override |
| `font_charset_file` | `path` | — | — | — | UTF-8 character corpus relative to the scene; combined with font_charset and static text |
| `font_link` | `enum` | — | `embedded`, `external`, `auto` | — | font storage policy: embedded/external/auto |
| `input` | `bool` | — | default `false` | — | text field: attaches the caret/keyboard flow |
| `animation_codec` | `enum` | — | `lossless`, `eaf4`, `eaf4_bounded`, `jpeg`, `hardware_jpeg` | — | animation frame policy: lossless patches, EAF4 4x4 inter-frame pixel delta, JPEG full frames, or JPEG when the target has hardware decoding |
| `svg_layout` | `enum` | — | `content`, `canvas` | — | SVG part placement: cropped content or original canvas |
| `morph_to` | `path` | — | — | — | SVG end shape with matching paths and paints |
| `morph` | `int` | — | 0…100 | — | Interpolation progress for SVG morph_to or raster warp_grid, in percent |
| `svg_element` | `string` | — | — | — | SVG element id; imports its painted bounds as an independent image |
| `tint` | `color` | — | — | — | SVG silhouette color; generates a runtime color setter |
| `image` | `path` | — | — | yes | image, animated image, video (optional FFmpeg), or compiled SVG file path |
| `video_start_ms` | `int` | — | 0…4294967295 | — | video clip start in milliseconds |
| `video_duration_ms` | `int` | — | 1…4294967295 | — | video clip duration in milliseconds; omitted imports to the end |
| `video_fit` | `enum` | — | `contain`, `cover`, `stretch` | — | build-time video aspect fit; contain pads with black |
| `video_loop_count` | `int` | — | 0…65535 | — | video playback count (default 1; 0 loops forever) |
| `video_max_decoded_bytes` | `int` | — | 1…9223372036854775807 | — | host retained RGBA pixel budget (default 256 MiB; not total process RSS) |
| `video_max_frames` | `int` | — | 1…65535 | — | maximum decoded video frames (default 4096) |
| `codec` | `enum` | — | `raw`, `lossless`, `jpeg`, `auto`, `speed`, `size`, `store`, `qoi`, `png`, `rle16`, `rle16_a8`, `rle32`, `default`, `hardware_jpeg` | — | image codec |
| `dither` | `bool` | — | — | — | reduce RGB565 banding in images and animations; overrides profile image_dither |
| `quality` | `int` | — | 1…100 | — | JPEG quality 1-100 (omitted = profile default) |
| `jpeg_quality` | `int` | — | 1…100 | — | legacy JPEG quality alias |
| `compress` | `bool` | — | — | — | image compression toggle (legacy; prefer codec) |
| `cache_policy` | `enum` | — | `mmap_direct`, `mmap`, `decode_lru`, `lru`, `preload` | — | image cache policy: mmap_direct, decode_lru or preload |
| `store_scale` | `number` | — | 0.05…1.0 | — | pre-scale factor applied when encoding |
| `max_fps` | `int` | — | 0…120 | — | animation import frame-rate cap; video defaults to 30, explicit 0 preserves source timestamps |
| `fit` | `enum` | — | default stretch; `stretch`, `fill`, `contain`, `cover`, `native` | — | image fit mode (native draws 1:1 native pixels centered in the box with tight rotated dirty bounds) |
| `position_x` | `number` | — | default 0.5; 0.0…1.0 | — | image fit horizontal alignment |
| `position_y` | `number` | — | default 0.5; 0.0…1.0 | — | image fit vertical alignment |
| `rotation` | `int` | — | default 0; -32768…32767 | scene: image; template: — | clockwise image rotation around the bounding-box center; source alpha is supported; clipped to the box |
| `scalable` | `bool` | — | default `false` | — | enable runtime image scaling |
| `scale` | `number` | — | default 1.0; 0.0625…16.0 | — | initial runtime image scale |
| `min_scale` | `number` | — | default 0.5; 0.0625…16.0 | — | minimum runtime image scale |
| `max_scale` | `number` | — | default 4.0; 0.0625…16.0 | — | maximum runtime image scale |
| `enabled` | `bool` | — | — | — | initial interaction state; when present, exposes a runtime enabled property inherited by descendant controls |
| `disabled_color` | `color` | — | default #808080 | — | disabled-state overlay color |
| `disabled_opacity` | `int` | — | default 112; 0…255 | — | disabled-state overlay opacity |
| `bind_target` | `enum` | — | `visible`, `value`, `color`, `text`, `resource`, `data` | — | explicit bind state family |
| `dynamic` | `string_list` | — | — | — | runtime-mutable properties (e.g. text, color, visible, resource, x, y, w, h, opacity) |
| `callback` | `identifier` | — | — | — | app callback name; generates scene-qualified event helpers |
| `events` | `action_list` | — | — | — | input bindings: [{event, action, ...}] |
| `template` | `identifier` | — | — | — | declare this subtree as a render template |
| `max_instances` | `int` | — | 1…65535 | — | maximum simultaneously live template instances; included in the automatic pool requirement |
| `dynamic_color` | `bool` | — | — | — | template member exposes a per-instance color slot |
| `dynamic_image` | `bool` | — | — | — | template image exposes a per-instance resource slot |
| `text_wrap` | `bool` | — | default `false` | — | opt-in multiline layout with per-line alignment and last-line ellipsis |

</details>

<details>
<summary>Show fields shared by every Widget</summary>

| Field | Type | Required | Default / range | Dynamic | Compiler definition |
|---|---|---:|---|---:|---|
| `parent_name` | `string` | — | — | — | parent by name instead of index |

</details>
