"""Run the actual local editor with an example backdrop, without a presentation host."""
import argparse
import base64
import json
from pathlib import Path
import tempfile
from render_examples import HERE, ribbons
from studio import Editor, validate_library
from animation import render_fusion


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--style",type=int,choices=range(1,5),default=1)
    cli.add_argument("--no-browser",action="store_true")
    cli.add_argument("--output-dir",type=Path,default=Path.cwd())
    args=cli.parse_args()
    styles=validate_library(json.loads((HERE/"styles.json").read_text(encoding="utf-8")))
    chosen=styles["styles"][args.style-1]
    bg=ribbons((960,480))
    rect=(128,104,704,272)
    editor=Editor(bg,rect,chosen["preset"],chosen["options"],initial_mode=chosen.get("mode","static"))
    print(editor.start(launch=not args.no_browser),flush=True)
    editor.done.wait()
    editor.acknowledged.wait(1)
    result=editor.result
    if not result:
        print("Cancelled. No output written.")
        return
    args.output_dir.mkdir(parents=True,exist_ok=True)
    # A fresh directory ensures subsequent runs never overwrite an earlier test.
    folder=Path(tempfile.mkdtemp(prefix="liuli-",dir=args.output_dir))
    bg.save(folder/"background.png")
    if result["mode"]=="fusion":
        out=folder/"layer.gif"
        render_fusion(folder/"background.png",out,rect,result["preset"],result["options"],fps=12)
    else:
        out=folder/"layer.png"
        out.write_bytes(base64.b64decode(result["asset"]))
    entry={k:result[k] for k in ("preset","options","mode")}
    library=validate_library({"version":1,"styles":[dict(name=chosen["name"]+" · 试调",**entry)]})
    (folder/"style.json").write_text(json.dumps(library,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Background 960 x 480. Place the transparent layer at x=128, y=104.")
    print(folder.resolve())


if __name__=="__main__":
    main()
