# NeveGram

NeveGram is an Android Telegram-FOSS based client with a dedicated NeveGram section and a local Plugin Center.

## Plugin Center

Open **NeveGram → Центр плагинов → Выбрать файл плагина** and import a JSON manifest from the phone.

A manifest contains:
- `id`, `name`, `version`, and optional `description`;
- optional `permissions` metadata;
- up to 10 declarative actions.

Supported built-in actions:
- `show_message` — show a message inside the app;
- `copy_text` — copy text to the clipboard;
- `open_https` — open an HTTPS link;
- `toggle_setting` — toggle a plugin-local boolean preference.

Example: [nevegram-plugin-example.json](examples/nevegram-plugin-example.json).

For safety, Plugin Center does not load or execute arbitrary APK, DEX, or JAR code. Plugin actions are restricted to the built-in allowlist.

## Build

Pushes to `main` start the Android APK workflow. The release artifact is published as **NeveGram-APK** in GitHub Actions.

The workflow requires the repository secrets `TELEGRAM_API_ID` and `TELEGRAM_API_HASH`.

## Source and licensing

The Android base is Telegram-FOSS. Preserve its GPL-2.0 notices and publish the corresponding source changes when distributing modified builds.
