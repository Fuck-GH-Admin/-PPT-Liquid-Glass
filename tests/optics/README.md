# Native optics capability probe (3 slides)
Open native-optics-probe.pptx in WPS Linux and Microsoft PowerPoint separately; record exact version/OS. This deck is generated using standard DrawingML and an Office Morph extension with fade fallback, not via either native host. Structural checks are not playback verification.

1. Slide 1: A alpha; B gradient alpha; C glow/soft edge; D native image blur; E rounded image clipping and crop; F pre-rendered reference (not native optics). Inspect edit view and full-screen, then save a copy and reopen. Do not interpret blur of an image as backdrop blur; bars behind A/B/C should remain sharp.
2. Slide 2 -> 3: matched named editable freeform (72 points, same winding), gradient shape, cropped image whose blur changes. Record the transition at 30+ fps if possible. Determine for each whether the object truly interpolates, cross-fades, jumps, or loses its effects. Inspect separately for source image crop vs true resampling of underlying slide content. If the whole slide cross-fades, Morph is not confirmed; the XML deliberately includes a fade fallback.
3. PowerPoint artistic Glass is a picture filter, not a shader over arbitrary lower slide layers. Test this manually on the cropped picture via Picture Format / Artistic Effects / Glass. Check moving the image, native blur, 3D bevel and shape fill options independently. WPS may expose fewer of these through its JS API; GUI availability does not prove JS API support.

Record an observed result for each: PASS / PARTIAL / FAIL / NOT TESTED; include app/version, screenshots/video, reopened-copy results, and XML diff. Do not infer native capability from another renderer, or promise that an XML property is rendered simply because it parses.

References:
- Microsoft Shape / FillFormat / GradientStop and MsoPictureEffectType docs (Picture Effects Glass and Blur)
- Microsoft Morph tips (1:1 object name and edit point matching)
- WPS wpp Shape and FillFormat objects; WPS 365 shape and transition guides
- MS-PPTX p159:morph extension (2015/09 namespace, AlternateContent fade fallback)
