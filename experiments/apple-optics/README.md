# LIULI — Apple-inspired optics quality experiment

**Experiment only. Do not merge automatically or replace the existing materials.**
Baseline is commit 9049a213dcfa07ca277dd7f056b562856c8b5d6cb76f913bf53f8d8d9b459fad, v0.3-dev. No production source, preset, host adapter, installer, or workflow is modified. This directory is never imported by the plugin.

## Visual results

Each board contains the original A and experimental B/C/D, with precisely the same original background, geometry, text, shadow and output resolution. All surfaces are calculated by the material renderer or the independent experimental optical routine, not generated concept art. The original light backdrop is from the project's approved Clarity study; the other two backdrops are newly generated original graphics. Apple reference images are linked, not copied into the repository.

- [Light studio](results/comparison-light.jpg)
- [Vivid environment](results/comparison-color.jpg)
- [Dark environment](results/comparison-dark.jpg)
- [Magnified edge comparison](results/rim-detail.jpg)
- [Parameters / calculated peak offsets](results/parameters.json)

## References and published parameters

Apple's June 9, 2025 design announcement and WWDC25 session:
- https://www.apple.com/newsroom/2025/06/apple-introduces-a-delightful-and-elegant-new-software-design/
- https://www.apple.com/newsroom/2025/06/apple-elevates-the-iphone-experience-with-ios-26/
- https://developer.apple.com/videos/play/wwdc2025/219/
- https://developer.apple.com/design/human-interface-guidelines/materials

The official sources describe adaptive lensing, reflection, highlights and size-related thickness, but do not disclose the actual optical shader coefficients. The Regular and Clear materials have different legibility requirements.

Third-party public documentation, not Apple implementation or measured Apple coefficients:
- https://kube.io/blog/liquid-glass-css-svg/ — quarter-circle and quartic cross-section height profiles; curvature-derived refraction. The demonstration publishes several different blur and specular values depending on control.
- https://github.com/Oliverrr2424/webgl-apple-liquid-glass (MIT; README material table) — edgeReach 0.14, edgeWidth 0.21 (ratio of short *half* side), refraction 84 (library-specific), dispersion 2.0 display px, rim 0.24, reflection 0.31, highlight 0.34, echo 0.28, hairline 0.92, frost 0. These are not directly transferable numerical scales.
- https://github.com/Kyant0/AndroidLiquidGlass (Apache-2.0) — Compose multiplatform backdrop rendering and lens interactions.
- https://github.com/shayann07/liquidglass/blob/main/docs/research/parameters.md — community research notes, explicitly distinguish derivation, reported measurements and author choices. Suggested IOR 1.5; circular bevel exponent 2 and quartic exponent 4; suggested separation of refraction band from lit bevel, band:bevel approximately 4–7:1. The claimed device-matched displacement range is third-party evidence, not verified independently here.
- https://github.com/shuding/liquid-glass (MIT) — SVG displacement-map approach. Not executed or imported by this experiment.

Reference access: 2026-12-10. These sources guide the choice of independent experimental parameters. No upstream source code is vendored.

## Experiment design

A uses the existing crystal material unchanged. B uses an analytical quartic optical cross section at the same nominal peak rim displacement and band width, preserving the baseline lighting terms. C uses an intermediate cross-section exponent, independently wider bending band, narrow opposed specular lobes, and sampled surrounding-scene reflection. D varies the C-style approach with moderate additional environment reflection and spatially graded scattering. The use of "meniscus reflection" in the figure is an artistic approximation, not a physical simulation of a full glass meniscus.

Parameters are recorded in results/parameters.json. Peak ratios are analytical targets at the edge, not measured subpixel displacement maxima. The reflected color is a local 2D background proxy for an environment map, not full ray-traced light transport. Only clear crystal is tested. Colored absorption, masks with sharp corners, animation/fusion and host integration are not changed or certified.

## Findings

- Original A retains a broader inner reflection/caustic; it looks more substantial on the light artwork.
- B concentrates the change closer to the contour, with a softer transition into the clear interior; on high-contrast backgrounds, the rim looks less bulky.
- C's independent edge illumination and lensing create a finer, more controlled outline, with stronger emphasis on the two opposite edges. It is the most promising direction for lightweight UI-like glass.
- D softens some of the sharper background detail; the improvement over C is subtle. It can trade clarity for a slightly gentler appearance.
- No single variant is an objectively established winner. Keep the original thick/polished appearance. These figures test alternative visual directions, not pixel parity with iOS.

## Reproduction and verification

Run with the existing project virtual environment:
    python experiments/apple-optics/compare.py

The script renders 12 scenes, verifies that outside regions are unchanged and that each alternative differs from the baseline, and saves three comparison boards plus magnified edge details. This is an offline renderer experiment; it does not claim native WPS or PowerPoint playback validation.
