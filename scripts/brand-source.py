#!/usr/bin/env python3
"""Apply NeveGram package, label and launcher-icon branding to Telegram-FOSS."""
from pathlib import Path
import math
import re
import struct
import sys
import zlib

root = Path(sys.argv[1] if len(sys.argv) > 1 else "Telegram-FOSS")
app = root / "TMessagesProj"
props = root / "gradle.properties"
if not props.is_file() or not app.is_dir():
    raise SystemExit("Telegram-FOSS source tree is incomplete (gradle.properties/TMessagesProj missing).")

text = props.read_text(encoding="utf-8")
pattern = re.compile(r"(?m)^APP_PACKAGE=.*$")
if not pattern.search(text):
    raise SystemExit("APP_PACKAGE setting was not found in gradle.properties")
props.write_text(pattern.sub("APP_PACKAGE=org.nevegram.messenger", text, count=1), encoding="utf-8")

strings = app / "src/main/res/values/strings.xml"
if strings.is_file():
    text = strings.read_text(encoding="utf-8")
    replacements = {"AppName": "NeveGram", "AppNameBeta": "NeveGram Beta",
                    "app_name": "NeveGram", "app_name_beta": "NeveGram Beta"}
    for key, value in replacements.items():
        text = re.sub(rf'(<string\s+name="{re.escape(key)}"\s*>).*?(</string>)',
                      lambda m, v=value: m.group(1) + v + m.group(2),
                      text, flags=re.DOTALL)
    strings.write_text(text, encoding="utf-8")

manifest_count = 0
for manifest in app.rglob("AndroidManifest*.xml"):
    text = manifest.read_text(encoding="utf-8")
    updated = re.sub(r'android:label="Telegram FOSS Beta"', 'android:label="NeveGram Beta"', text)
    updated = re.sub(r'android:label="Telegram FOSS"', 'android:label="NeveGram"', updated)
    # The default launcher alias is the one Android displays; set its icon explicitly.
    alias = re.compile(r'(<activity-alias\b(?:(?!</activity-alias>).)*?android:name="org\.telegram\.messenger\.DefaultIcon"(?:(?!</activity-alias>).)*?>)', re.DOTALL)
    def brand_default_icon(match):
        block = match.group(1)
        if 'android:icon=' not in block:
            block = block[:-1] + '\n            android:icon="@mipmap/ic_launcher"\n            android:roundIcon="@mipmap/ic_launcher_round">'
        return block
    updated = alias.sub(brand_default_icon, updated, count=1)
    if updated != text:
        manifest.write_text(updated, encoding="utf-8")
        manifest_count += 1

res = app / "src/main/res"
(res / "mipmap-anydpi-v26").mkdir(parents=True, exist_ok=True)
(res / "drawable").mkdir(parents=True, exist_ok=True)
(res / "drawable/nevegram_icon_bg.xml").write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<vector xmlns:android="http://schemas.android.com/apk/res/android" '
    'android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">'
    '<path android:fillColor="#25204A" android:pathData="M0,0h108v108h-108z"/>'
    '</vector>\n', encoding="utf-8")
(res / "drawable/nevegram_icon_fg.xml").write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<vector xmlns:android="http://schemas.android.com/apk/res/android" '
    'android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">'
    '<path android:fillColor="#FFFFFF" android:pathData="M30,76V32h10l28,29V32h10v44H68L40,47v29z"/>'
    '</vector>\n', encoding="utf-8")
for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
    (res / "mipmap-anydpi-v26" / name).write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">'
        '<background android:drawable="@drawable/nevegram_icon_bg"/>'
        '<foreground android:drawable="@drawable/nevegram_icon_fg"/>'
        '<monochrome android:drawable="@drawable/nevegram_icon_fg"/>'
        '</adaptive-icon>\n', encoding="utf-8")

def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)

def make_png(size):
    # Draw a rounded violet tile with a crisp white NeveGram "N" mark.
    pixels = bytearray()
    scale = size / 108.0
    segments = [((34, 76), (34, 32)), ((34, 32), (74, 76)), ((74, 76), (74, 32))]
    stroke = 8.5 * scale
    radius = 15 * scale
    for y in range(size):
        pixels.append(0)
        for x in range(size):
            cx, cy = x + 0.5, y + 0.5
            # Rounded-square silhouette.
            qx = max(0, abs(cx - size / 2) - (size / 2 - radius))
            qy = max(0, abs(cy - size / 2) - (size / 2 - radius))
            inside = qx*qx + qy*qy <= radius*radius if (abs(cx-size/2) > size/2-radius and abs(cy-size/2) > size/2-radius) else True
            if not inside:
                pixels.extend((0, 0, 0, 0))
                continue
            rgb = [37, 32, 74]
            for (x1,y1),(x2,y2) in segments:
                x1*=scale; y1*=scale; x2*=scale; y2*=scale
                dx,dy=x2-x1,y2-y1
                t=max(0,min(1,((cx-x1)*dx+(cy-y1)*dy)/(dx*dx+dy*dy)))
                if (cx-(x1+t*dx))**2+(cy-(y1+t*dy))**2 <= (stroke/2)**2:
                    rgb=[255,255,255]
                    break
            pixels.extend((*rgb,255))
    raw = bytes(pixels)
    return b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + png_chunk(b"IDAT", zlib.compress(raw, 9)) + png_chunk(b"IEND", b"")

for density, size in (("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)):
    folder = res / f"mipmap-{density}"
    folder.mkdir(parents=True, exist_ok=True)
    data = make_png(size)
    (folder / "ic_launcher.png").write_bytes(data)
    (folder / "ic_launcher_round.png").write_bytes(data)

print("NeveGram package ID and app labels applied.")
print(f"Manifest files updated: {manifest_count}")
print("NeveGram adaptive and legacy launcher icons generated.")
