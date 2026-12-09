"""Conservative visual smoke check. Similarity is not a full rendering oracle."""
import json,itertools
from pathlib import Path
import numpy as np
from PIL import Image
d=Path("wps-evidence")
ref=np.asarray(Image.open("demo/LiquidGlass-one-slide.png").convert("RGB"),dtype=np.int16)
frames=[]
for path in sorted(d.glob("frame-*.png")):
    im=Image.open(path).convert("RGB")
    if im.size!=(1600,900): raise SystemExit("Unexpected display size")
    frames.append(np.asarray(im,dtype=np.int16))
if len(frames)<3:raise SystemExit("No sufficient actual WPS screenshots")
# Compare areas outside the animated card to the independently generated reference.
def static(a):
    return np.concatenate((a[70:260,80:1510].reshape(-1,3),a[300:650,1065:1510].reshape(-1,3),a[760:850,80:1510].reshape(-1,3)))
ref_static=static(ref)
mae=[float(np.abs(static(a)-ref_static).mean()) for a in frames]
# The entire large card has a fixed position. Motion is expected in the optical
# rim, not in the right-hand cards. Mask the cursor (outside the regions).
def motion(a,b):
    delta=np.max(np.abs(a-b),axis=2)
    return (float(np.mean(delta[303:645,94:1016]>4)),
            float(np.mean(delta[303:645,1070:1507]>4)))
pairs=[motion(a,b) for a,b in itertools.combinations(frames,2)]
# Require slide appearance in every frame, plus visible localized change.
motion_score=max((v for v,s in pairs if s<0.003),default=0)
report={"scope":"WPS real GUI playback only; no add-in install/apply verified",
        "frames":len(frames),"reference_static_MAE":mae,
        "max_localized_changed_fraction":motion_score,
        "static_frame_threshold":20,"motion_threshold":0.001}
report["passed"]=max(mae)<20 and motion_score>0.001
(d/"result.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
if not report["passed"]:raise SystemExit("Playback not verified. Inspect screenshots and logs.")
