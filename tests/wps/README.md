# Bounded WPS Actions experiment

This manually rerunnable smoke job checks **the playback carrier in a real Linux WPS application**, not the WPS add-in itself. It uses a pinned official x86-64 WPS 12.1.2.29183 package and SHA-256 published in the Flathub packaging manifest:
https://github.com/flathub/cn.wps.wps_365/blob/master/cn.wps.wps_365.yml
Version/update notes: https://linux.wps.cn/wpslinuxlog

An ephemeral Ubuntu runner installs WPS and a virtual desktop, opens the existing generated single-slide PPTX in WPS, activates its actual document window, starts slideshow with F5, and records seven actual screenshots. A conservative reference similarity and localized motion check rejects missing slides and unchanged frames. Screenshots and logs are the primary evidence; passing does not certify all host versions, round-trip preservation or the plugin.

Scope limits: no WPS credentials, license circumvention, unofficial binaries, persistent runners, public services, or modification of the user's server OS. No package binary uploaded as artifact. If download/install/start fails or first-launch dialogs prevent capture, inspect logs; do not repeatedly increase deployment complexity. Only after a successful playback baseline should an official wpsjs debug-based add-in application/save/reopen probe be attempted. This workflow is experimental, not a required product CI gate.
