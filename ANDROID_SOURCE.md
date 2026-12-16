# Android source for NeveGram

NeveGram currently uses Telegram-FOSS as its planned Android base.

## Download the Android source

From the repository root on Windows (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\get-telegram-foss.ps1
```

On Linux / WSL:

```bash
bash scripts/get-telegram-foss.sh
```

Both scripts clone the upstream repository with its Git submodules into `Telegram-FOSS/`. They do not overwrite an existing folder.

Upstream: https://github.com/Telegram-FOSS-Team/Telegram-FOSS

## Important status

- The upstream project is an Android application source tree, not a server project.
- Its README says Windows builds are unsupported and lists Android NDK, Go, and Ninja as native build requirements.
- Downloading the source does not automatically integrate NeveGram features or produce an APK.
- The NeveGram starter kit remains separate. Its theme and plugin-related code must be reviewed and integrated against the actual upstream classes before claiming those features work.
- Do not commit `API_KEYS`, signing keystores, passwords, or private tokens. Keep credentials local or in GitHub Actions Secrets.
- Telegram-FOSS is licensed under GPL-2.0. Preserve its license and publish corresponding source changes when distributing a modified build.
