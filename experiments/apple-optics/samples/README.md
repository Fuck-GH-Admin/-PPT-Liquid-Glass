# C / Polished Crystal and D / Luminous Clear — sample decks

Experimental samples only. The current production renderer is untouched.

- C-Polished-Crystal.pptx — 4 slides, stronger and crisper refractive outline.
- D-Luminous-Clear.pptx — 4 slides, slightly more environment reflection and spatially graded scattering.
- overview.jpg — all eight actual rendered slide previews, arranged side by side.
- compare-1.jpg through compare-4.jpg — corresponding full page and detailed crops.
- C/page-*.jpg and D/page-*.jpg — individual slide previews.
- manifest.json — exact shared scene geometry, foreground text, material presets and experimental coefficients.

Both decks share 4 compositions (light cover, dark interface, colored glass
palette, custom contours), with identical editable foreground text, source
backgrounds, shape bounds, material absorption and shadow settings. C/D
clear surfaces use the existing experimental functions; the sample script
adds the existing colored transmission model before reflection for tinted
materials. Shapes with concave corners and holes use the existing mask
distance-field renderer. Differences between decks are experimental optical
parameters, not a change of scene or typography.

The PNG layers are embedded in the PPTX; they are not native editable optical
shaders. These are static renderer-generated application samples, not
screenshots of WPS or PowerPoint. No new host or animation verification is
claimed. The intermediate layer files can be regenerated.

Reproduce with the project's existing virtual environment:
    python experiments/apple-optics/sample_decks.py

The generator verifies matching scene manifests, outline alpha, editable text
counts and PPTX ZIP integrity. Both decks were reopened by python-pptx and
their native text and shape bounds compared.
