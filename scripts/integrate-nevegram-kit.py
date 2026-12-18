#!/usr/bin/env python3
"""Safely copy the bundled NeveGram Android modules into Telegram-FOSS."""
from pathlib import Path, PurePosixPath
import shutil
import sys
import zipfile

def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: integrate-nevegram-kit.py PATH_TO_TELEGRAM_FOSS", file=sys.stderr)
        return 2

    tg = Path(sys.argv[1]).resolve()
    java_root = tg / "TMessagesProj/src/main/java"
    app_loader = java_root / "org/telegram/messenger/ApplicationLoader.java"
    archive = Path(__file__).resolve().parents[1] / "nevegram-kit.zip"

    if not java_root.is_dir() or not app_loader.is_file():
        raise SystemExit(f"Not a Telegram-FOSS source tree: {tg}")
    if not archive.is_file():
        raise SystemExit(f"NeveGram module archive not found: {archive}")

    prefix = PurePosixPath("nevegram-kit/android/org")
    copied = 0
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            member = PurePosixPath(info.filename)
            if info.is_dir() or member.parts[:len(prefix.parts)] != prefix.parts:
                continue
            relative = member.relative_to(prefix)
            if ".." in relative.parts:
                raise SystemExit(f"Unsafe archive path: {info.filename}")
            destination = java_root / Path(*relative.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(zf.read(info))
            copied += 1

    required = [
        java_root / "org/telegram/messenger/mod/HistoryStore.java",
        java_root / "org/telegram/messenger/mod/plugins/PluginManager.java",
        java_root / "org/telegram/ui/mod/ModSettingsActivity.java",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise SystemExit("Required NeveGram modules were not copied: " + ", ".join(missing))

    source = app_loader.read_text(encoding="utf-8")
    marker = "org.telegram.messenger.mod.plugins.PluginManager.init();"
    if marker not in source:
        anchor = """        if (applicationContext == null) {
            applicationContext = getApplicationContext();
        }"""
        if source.count(anchor) != 1:
            raise SystemExit("Could not safely locate ApplicationLoader context initialization hook.")
        injection = anchor + """

        // Initialize NeveGram's local history and bundled plugin registry.
        try {
            org.telegram.messenger.mod.HistoryStore.get();
            org.telegram.messenger.mod.plugins.PluginManager.init();
        } catch (Throwable error) {
            FileLog.e(error);
        }"""
        source = source.replace(anchor, injection, 1)
        app_loader.write_text(source, encoding="utf-8")

    print(f"Copied {copied} NeveGram Java module files.")
    print("Initialized HistoryStore and the bundled PluginManager at application startup.")
    print("Note: custom file-based plugin installation and the settings entry still require UI integration.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
