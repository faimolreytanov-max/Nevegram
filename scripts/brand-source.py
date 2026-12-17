#!/usr/bin/env python3
"""Apply NeveGram branding to a freshly checked-out Telegram-FOSS source tree."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else "Telegram-FOSS")

props = root / "gradle.properties"
if not props.is_file():
    raise SystemExit(f"Missing source file: {props}")

text = props.read_text(encoding="utf-8")
pattern = re.compile(r"(?m)^APP_PACKAGE=.*$")
if not pattern.search(text):
    raise SystemExit("APP_PACKAGE setting was not found in gradle.properties")
text = pattern.sub("APP_PACKAGE=org.nevegram.messenger", text, count=1)
props.write_text(text, encoding="utf-8")

strings = root / "TMessagesProj/src/main/res/values/strings.xml"
if strings.is_file():
    text = strings.read_text(encoding="utf-8")
    replacements = {
        "AppName": "NeveGram",
        "AppNameBeta": "NeveGram Beta",
        "app_name": "NeveGram",
        "app_name_beta": "NeveGram Beta",
    }
    for key, value in replacements.items():
        text = re.sub(
            rf'(<string\s+name="{re.escape(key)}"\s*>).*?(</string>)',
            lambda m, v=value: m.group(1) + v + m.group(2),
            text,
            flags=re.DOTALL,
        )
    strings.write_text(text, encoding="utf-8")

manifest_count = 0
for manifest in (root / "TMessagesProj").rglob("AndroidManifest*.xml"):
    text = manifest.read_text(encoding="utf-8")
    updated = re.sub(
        r'android:label="Telegram FOSS Beta"',
        'android:label="NeveGram Beta"',
        text,
    )
    updated = re.sub(
        r'android:label="Telegram FOSS"',
        'android:label="NeveGram"',
        updated,
    )
    if updated != text:
        manifest.write_text(updated, encoding="utf-8")
        manifest_count += 1

print("NeveGram package ID and app labels applied.")
print(f"Manifest files updated: {manifest_count}")
