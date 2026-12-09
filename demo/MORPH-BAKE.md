# Experimental shape / fusion baking

This standalone prototype proves that shape topology and refraction are evaluated
together for each frame. It is not integrated into the WPS or PowerPoint add-ins.
It does not use a stretched raster of a static glass image.

- Two rounded SDF capsules move toward one another; a smooth union creates the
  connecting neck. A distance-field interpolation settles into a single capsule.
- Every frame derives normals and depth again, then uses the existing Glass
  optical shader (refraction, caustics, directional highlights, dispersion).
- Output is an opaque fixed-region composite with the original backdrop. This
  avoids relying on transparent-video support or hard GIF alpha edges.
- The GIF is a low-rate visual preview. When FFmpeg with libx264 is available,
  the script also exports silent H.264/yuv420p MP4 at the requested frame rate.
- Region location and geometry must be frozen between bake and presentation.
  The prototype does not yet export a timed native slide media object, track text,
  support moving source backgrounds, or supply a keyframe editor.

Reproduce:

    python src/morph_bake.py demo/one-slide-assets/background.png demo/morph-bake --fps 30

Compatibility must be verified with real WPS/PowerPoint playback and reopen/save
round trips. The mere existence of an encoded MP4 is not a host compatibility test.
