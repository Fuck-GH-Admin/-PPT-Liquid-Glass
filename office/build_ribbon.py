"""Inject a RibbonX part into an Office-generated PPAM, preserving package parts."""
import argparse, os, zipfile, xml.etree.ElementTree as E
from pathlib import Path
REL="http://schemas.openxmlformats.org/package/2006/relationships"
CT="http://schemas.openxmlformats.org/package/2006/content-types"
TYPE="http://schemas.microsoft.com/office/2006/relationships/ui/extensibility"
PART="customUI/customUI.xml"
def pack(source, dest, ribbon):
    source,dest,ribbon=map(Path,(source,dest,ribbon))
    if source.resolve()==dest.resolve(): raise ValueError("Use a distinct output file.")
    xml=ribbon.read_bytes(); E.fromstring(xml)
    tmp=dest.with_name(dest.name+".tmp")
    try:
        with zipfile.ZipFile(source) as src:
            names=set(src.namelist())
            if not {"ppt/vbaProject.bin","ppt/presentation.xml","_rels/.rels","[Content_Types].xml"}<=names:
                raise ValueError("Expected an Office-generated VBA PowerPoint add-in.")
            rel=E.fromstring(src.read("_rels/.rels")); ct=E.fromstring(src.read("[Content_Types].xml"))
            if not any("addin.macroEnabled.main+xml" in e.get("ContentType","") for e in ct):
                raise ValueError("Input must be a .ppam add-in, not an ordinary macro-enabled presentation.")
            for node in list(rel):
                if node.get("Type")==TYPE: rel.remove(node)
            ids={e.get("Id") for e in rel}; rid="rIdLiquidGlass"; i=0
            while rid in ids: i+=1;rid=f"rIdLiquidGlass{i}"
            E.SubElement(rel,f"{{{REL}}}Relationship",{"Id":rid,"Type":TYPE,"Target":PART})
            for node in list(ct):
                if node.get("PartName")=="/"+PART:ct.remove(node)
            E.SubElement(ct,f"{{{CT}}}Override",{"PartName":"/"+PART,"ContentType":"application/xml"})
            with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as out:
                for item in src.infolist():
                    if item.filename not in (PART,"_rels/.rels","[Content_Types].xml"):
                        out.writestr(item,src.read(item.filename))
                out.writestr(PART,xml)
                out.writestr("_rels/.rels",E.tostring(rel,encoding="utf-8",xml_declaration=True))
                out.writestr("[Content_Types].xml",E.tostring(ct,encoding="utf-8",xml_declaration=True))
        os.replace(tmp,dest)
    finally:
        if tmp.exists():tmp.unlink()
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("source");a.add_argument("destination");a.add_argument("--ribbon",default=str(Path(__file__).with_name("customUI.xml")))
    args=a.parse_args();pack(args.source,args.destination,args.ribbon)
