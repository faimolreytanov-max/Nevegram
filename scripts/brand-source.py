#!/usr/bin/env python3
"""Apply NeveGram package, labels and supplied launcher artwork to Telegram-FOSS."""
from pathlib import Path
import re
import sys
from PIL import Image

root = Path(sys.argv[1] if len(sys.argv) > 1 else "Telegram-FOSS")
icon_path = Path(sys.argv[2] if len(sys.argv) > 2 else "assets/nevegram-icon.jpg")
app = root / "TMessagesProj"
props = root / "gradle.properties"
if not props.is_file() or not app.is_dir():
    raise SystemExit("Telegram-FOSS source tree is incomplete (gradle.properties/TMessagesProj missing).")
if not icon_path.is_file():
    raise SystemExit(f"NeveGram icon asset not found: {icon_path}")

text = props.read_text(encoding="utf-8")
pattern = re.compile(r"(?m)^APP_PACKAGE=.*$")
if not pattern.search(text):
    raise SystemExit("APP_PACKAGE setting was not found in gradle.properties")
props.write_text(pattern.sub("APP_PACKAGE=org.nevegram.messenger", text, count=1), encoding="utf-8")

strings = app / "src/main/res/values/strings.xml"
if strings.is_file():
    text = strings.read_text(encoding="utf-8")
    for key, value in {"AppName": "NeveGram", "AppNameBeta": "NeveGram Beta", "app_name": "NeveGram", "app_name_beta": "NeveGram Beta"}.items():
        text = re.sub(rf'(<string\s+name="{re.escape(key)}"\s*>).*?(</string>)',
                      lambda m, v=value: m.group(1) + v + m.group(2), text, flags=re.DOTALL)
    strings.write_text(text, encoding="utf-8")

manifest_count = 0
for manifest in app.rglob("AndroidManifest*.xml"):
    text = manifest.read_text(encoding="utf-8")
    updated = re.sub(r'android:label="Telegram FOSS Beta"', 'android:label="NeveGram Beta"', text)
    updated = re.sub(r'android:label="Telegram FOSS"', 'android:label="NeveGram"', updated)
    alias = re.compile(r'(<activity-alias\b(?:(?!</activity-alias>).)*?android:name="org\.telegram\.messenger\.DefaultIcon"(?:(?!</activity-alias>).)*?>)', re.DOTALL)
    def brand_default_icon(match):
        block = match.group(1)
        for attr, value in (("icon", "@mipmap/ic_launcher"), ("roundIcon", "@mipmap/ic_launcher_round")):
            pattern = rf'android:{attr}="[^"]*"'
            replacement = f'android:{attr}="{value}"'
            if re.search(pattern, block):
                block = re.sub(pattern, replacement, block, count=1)
            else:
                block = block[:-1] + f'\n            {replacement}>'
        return block
    updated = alias.sub(brand_default_icon, updated, count=1)
    if updated != text:
        manifest.write_text(updated, encoding="utf-8")
        manifest_count += 1

res = app / "src/main/res"
(res / "mipmap-anydpi-v26").mkdir(parents=True, exist_ok=True)
(res / "drawable-nodpi").mkdir(parents=True, exist_ok=True)
with Image.open(icon_path) as source:
    image = source.convert("RGB")
    if image.width != image.height:
        side = min(image.size)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side))
    image.save(res / "drawable-nodpi/nevegram_icon.png", format="PNG", optimize=True)
    for density, size in (("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)):
        folder = res / f"mipmap-{density}"
        folder.mkdir(parents=True, exist_ok=True)
        resampling = getattr(Image, "Resampling", Image)\n        resized = image.resize((size, size), resampling.LANCZOS)
        resized.save(folder / "ic_launcher.png", format="PNG", optimize=True)
        resized.save(folder / "ic_launcher_round.png", format="PNG", optimize=True)

(res / "drawable/nevegram_icon_bg.xml").write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">'
    '<path android:fillColor="#020817" android:pathData="M0,0h108v108h-108z"/></vector>\n', encoding="utf-8")
(res / "drawable/nevegram_icon_fg.xml").write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<bitmap xmlns:android="http://schemas.android.com/apk/res/android" android:src="@drawable/nevegram_icon" android:gravity="fill"/>\n', encoding="utf-8")
for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
    (res / "mipmap-anydpi-v26" / name).write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">'
        '<background android:drawable="@drawable/nevegram_icon_bg"/>'
        '<foreground android:drawable="@drawable/nevegram_icon_fg"/>'
        '</adaptive-icon>\n', encoding="utf-8")
print("NeveGram package ID and app labels applied.")
print(f"Manifest files updated: {manifest_count}")
print("Supplied NeveGram launcher artwork installed for adaptive and legacy launchers.")
