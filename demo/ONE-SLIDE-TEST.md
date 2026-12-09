# Single-slide material demo

The actual WPS JS adapter runs against a simulated WPS object model with the real Python bridge render function, then the material images and editable native text are assembled into a one-slide PPTX. The PNG and GIF are visual previews from the same materials, not WPS screen captures. Three real material renderer calls passed; actual WPS GUI, JS Core, installation, and playback remain unverified. The server has no WPS or Xvfb and limited available memory.

Reproduce from repo: LG_PYTHON=/path/to/.venv/bin/python node demo/one_slide_host.js
