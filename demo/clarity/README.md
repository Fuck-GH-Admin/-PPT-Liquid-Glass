# Clarity / native vs optical reference

The five-page deck is in tests/optics/native-optics-and-clarity.pptx.
Pages 1–3 are the original capability probe, unchanged. Page 4 is a visually
restrained native DrawingML approximation with gradient-alpha stops, rounded
editable shapes and drop shadows. Page 5 uses the identical scene, labels,
positions and dimensions, with newly rendered optical surfaces instead of
the native fills. All text remains native editable PPT text.

The scene is original and uses no Apple imagery or proprietary renderer.
The new experimental shader in src/clarity_glass.py provides a clear center,
rounded thick bezel, curved normal-dependent background displacement,
small chromatic separation, directional neutral rim reflection and a shadow
outside the shape rather than smoky tint over the center. It is a static
visual reference, not a claim of an Apple-exact material or real WPS/PPT rendering.
The JPG preview shows the actual renderer composite, not a screenshot of WPS.

Reproduce: python tests/optics/append_clarity.py

The prior WPS Actions run 48356689702 successfully completed checkout, WPS
package download and installation, but failed at the actual GUI capture
step. Thus the native page's appearance and compatibility still require
opening in WPS/PowerPoint. This visual benchmark does not change the
production adapters or renderer presets yet.
