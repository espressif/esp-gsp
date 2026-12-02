# Motion driven by application inputs

This 160 × 96 scene uses the same timeline API for a gaze, two eyelids, a mouth, a status light and a meter. Build a deployable RGB565 bundle and a C interface from the repository root.

```sh
gspc pack examples/usage/motion/scene.json --pixel-format rgb565 --deployable \
    --gen-dir /tmp/gsp-motion/gen --api-header /tmp/gsp-motion/motion_ui.h \
    --inspect -o /tmp/gsp-motion/motion.gspb
gspc bundle-info /tmp/gsp-motion/motion.gspb
```

Preview the bundle with `gsp_sim_host --bundle /tmp/gsp-motion/motion.gspb`. Tap either eye to blink once. Playing the clip with looping enabled adds a variable 2.2–4.5 second pause between blinks.

Include the generated scene headers and `motion_controller.h` in the application. Keep one controller per UI, call its functions from a single application worker and feed signed mono PCM from playback in 20 ms blocks. The helper takes the mean absolute sample value, follows rising levels immediately and releases toward silence. Applications with a speech envelope or viseme stream can drive their own authored clips directly.

```c
motion_controller_t voice = {0};
motion_set_state(ui, &voice, MOTION_SPEAKING);
motion_feed_pcm(ui, &voice, samples, sample_count);
gsp_motion_timeline_gaze_set_progress(ui, 65);
gsp_motion_timeline_blink_play(ui, false);
```

A clip with a duration gets a generated `set_progress(ui, percent)` helper. Values from 0 through 100 sample the whole authored interval, including intermediate keys, and hold the pose. For gaze, 0 looks left, 50 centers both eyes and 100 looks right. The speech clip drives both the mouth and the meter. Changing to idle or listening closes the mouth. The generated `.api.json` lists helper names and properties for authoring tools.

The left eye uses `"warp_grid": {"preset": "turn_x", "strength": 7}`. The right eye uses `{"points": [...]}` with four authored `[dx, dy]` pairs. Both forms accept morph values from −100 to 100. Custom grids take four or nine pairs in row-major order, from top-left to bottom-right. Each signed offset is in source pixels, from −128 to 127, at `morph=100`. The sampler interpolates displacements on a regular destination grid and samples the original texture at that location minus the offset. Positive horizontal offsets move detail to the right. The field is bilinear for both texture filters. Use `rotation_filter: "bilinear"` for fine movements or `"nearest"` for a cheaper texture sample. An unmasked layer at zero progress follows the ordinary image path. Give a silhouette a transparent border if it should move away from the texture edge.

An optional `alpha_mask` is a static PNG the same size as the original raster. Its alpha channel sets coverage in image-local coordinates. The compiler stores a single aligned A8 plane, which multiple layers can share. The aperture stays fixed as the texture deforms and follows the layer when it moves or rotates. A mask also works on its own. RGB565 and RGB888 scene images support both features. The compiler preserves the source grid at full resolution. Keep the affected layers small to limit sampled pixels. A bundle-specialized build retains the `image_warp` sampler only when a bundle or its declared dynamic inputs use it.
