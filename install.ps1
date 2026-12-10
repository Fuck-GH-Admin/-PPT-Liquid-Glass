# Run on a Windows desktop with Microsoft PowerPoint and Python 3.10+.
# Does not change Office Trust Center, macro policy, or machine-level settings.
param([string]$RawAddin = "", [switch]$BuildOnly)
$ErrorActionPreference = "Stop"
$source = $PSScriptRoot
$root = Join-Path $env:LOCALAPPDATA "PptLiquidGlass\v0.1"
New-Item -ItemType Directory -Path $root -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $root "src") -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $root "office") -Force | Out-Null
Copy-Item (Join-Path $source "src\glass.py") (Join-Path $root "src\glass.py") -Force
Copy-Item (Join-Path $source "src\materials.py") (Join-Path $root "src\materials.py") -Force
foreach ($name in @("pose.py", "pair.py", "animation.py", "morph_bake.py", "studio.py", "studio.html")) {
    Copy-Item (Join-Path $source "src\$name") (Join-Path $root "src\$name") -Force
}
Copy-Item (Join-Path $source "demo\v04\styles.json") (Join-Path $root "src\styles.json") -Force
Copy-Item (Join-Path $source "office\*") (Join-Path $root "office") -Force
$python = Join-Path $root ".venv\Scripts\python.exe"
if (!(Test-Path $python)) {
    if (Get-Command py -ErrorAction SilentlyContinue) { & py -3 -m venv (Join-Path $root ".venv") }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { & python -m venv (Join-Path $root ".venv") }
    else { throw "Python 3.10+ is required. Install it from python.org." }
    if ($LASTEXITCODE -ne 0) { throw "Could not create the project venv." }
}
& $python -m pip install "numpy>=1.26,<3" "Pillow>=10,<13" "scipy>=1.11,<2"
if ($LASTEXITCODE -ne 0) { throw "Could not install renderer dependencies." }
$raw = Join-Path $root "LiquidGlass.raw.ppam"
$final = Join-Path $root "LiquidGlass.ppam"
$registry = "HKCU:\Software\VB and VBA Program Settings\PptLiquidGlass\Config"
New-Item -Path $registry -Force | Out-Null
New-ItemProperty -Path $registry -Name InstallRoot -Value $root -PropertyType String -Force | Out-Null
$ppt = $null
$pres = $null
try {
    if (!$RawAddin) {
        $ppt = New-Object -ComObject PowerPoint.Application
        $ppt.Visible = -1
        $pres = $ppt.Presentations.Add(-1)
        [void]$pres.Slides.Add(1,12)
        try { [void]$pres.VBProject.VBComponents.Import((Join-Path $root "office\LiquidGlass.bas")) }
        catch { throw "PowerPoint blocked VBA project import. Use the manual import route in README.md, then rerun with -RawAddin path." }
        if (Test-Path $raw) { Remove-Item -LiteralPath $raw }
        $pres.SaveAs($raw,30,0)
        $pres.Close()
        $pres = $null
    } else {
        $raw = (Resolve-Path -LiteralPath $RawAddin).Path
    }
    if (!$BuildOnly) {
        if (!$ppt) { $ppt = New-Object -ComObject PowerPoint.Application }
        # Unload only a previous instance of this add-in, never other add-ins.
        foreach ($a in $ppt.AddIns) {
            if ($a.FullName -eq $final) { $a.Loaded = 0; break }
        }
    }
    & $python (Join-Path $root "office\build_ribbon.py") $raw $final
    if ($LASTEXITCODE -ne 0) { throw "RibbonX packaging failed." }
    if (!$BuildOnly) {
        $existing = $null
        foreach ($a in $ppt.AddIns) {
            if ($a.FullName -eq $final) { $existing = $a; break }
        }
        if (!$existing) { $existing = $ppt.AddIns.Add($final) }
        $existing.Loaded = -1
        if ($existing.Loaded -ne -1) { throw "Add-in built but not loaded. Check Office's normal trusted add-in settings." }
    }
    Write-Host "Add-in: $final"
    if (!$BuildOnly) { Write-Host "Look for the Liquid Glass tab in PowerPoint." }
} finally {
    if ($pres) { try { $pres.Saved = -1; $pres.Close() } catch {} }
    # Do not quit PowerPoint: it may have existing user documents.
}
