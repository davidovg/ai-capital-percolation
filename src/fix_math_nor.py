"""fix_math_nor.py — turn the NOR: sentinel in equation runs into Word's normal-text math style (<m:nor/>)."""
import sys, zipfile, shutil, re
src = sys.argv[1]; tmp = src + ".tmp"
with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename in ("word/document.xml", "word/footnotes.xml"):
            x = data.decode("utf-8")
            x = re.sub(r"<m:r><m:t([^>]*)>NOR:", r"<m:r><m:rPr><m:nor/></m:rPr><m:t\1>", x)
            data = x.encode("utf-8")
        zout.writestr(item, data)
shutil.move(tmp, src); print("nor fixed:", src)
