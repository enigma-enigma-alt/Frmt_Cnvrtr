# Building Frmt Cnvrtr

This guide is written for someone who doesn't build software every day. You type a few
commands into **PowerShell** (press the Windows key, type *PowerShell*, press Enter).

## What you need (one time only)

1. **Python 3.13** – the programming language the app is written in.
   Install it from the Microsoft Store (search "Python 3.13") or from
   [python.org](https://www.python.org/downloads/windows/).
2. **Inno Setup 6** – the free tool that makes the installer:
   ```powershell
   winget install JRSoftware.InnoSetup --scope user
   ```
3. **Git** – to download and update the project. You probably already have it.

## Build everything with one command

Open PowerShell **in the project folder** (in Explorer: open the folder, click the address bar,
type `powershell`, press Enter) and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

The first run takes a few minutes because it downloads the libraries. It then:

1. runs all automated tests,
2. packages the app,
3. **proves the packaged app works** by converting 16 sample files with it,
4. makes the portable zip and the installer.

When it says **Done**, the `dist` folder contains:

| File | What it is |
|---|---|
| `FrmtCnvrtr-<version>-setup.exe` | The installer to give to people. |
| `FrmtCnvrtr-<version>-portable.zip` | The app without installing: unzip it and double-click `FrmtCnvrtr.exe`. (No right-click menu.) |
| `FrmtCnvrtr\` | The same app, unzipped. |

Faster variants:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1 -SkipTests
```
```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1 -SkipInstaller
```

If something fails, the last red lines say which step went wrong.

## Just trying the app while developing

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

## Releasing a new version

1. Change the version number in `src/frmt_cnvrtr/__init__.py` (for example `1.0.1`).
2. Add a section for it at the top of `CHANGELOG.md`.
3. Build and run through `docs/MANUAL_TEST_CHECKLIST.md`.
4. Publishing on GitHub is automated by the release workflow (see the README once milestone (h)
   is merged).

## What the installer does

- Installs **for the current user only** by default, into
  `%LOCALAPPDATA%\Programs\Frmt Cnvrtr` – no administrator password needed. People who are
  administrators can choose "Install for all users" instead.
- Adds a Start-menu entry and, if ticked, a desktop icon.
- If ticked (on by default), adds **"Convert with Frmt Cnvrtr…"** to the right-click menu for
  every supported file type. On Windows 11 it appears under **Show more options**: putting it in
  the new short menu requires a signed app package, which is a bigger project.
- Uninstalling (Settings → Apps → Frmt Cnvrtr → Uninstall) removes the program, the shortcuts and
  the right-click entries. Personal settings in `%APPDATA%\Frmt Cnvrtr` are kept, as most
  Windows apps do; delete that folder to remove them too.

## Windows "protected your PC" message

Because the installer isn't **code-signed**, Windows SmartScreen may show *"Windows protected your
PC"* the first time people run it. They can click **More info → Run anyway**. The message goes
away as more people download the app, or permanently with a code-signing certificate (a paid
yearly certificate from a certificate authority) – something to consider for a wider release.

## Some antivirus programs

Apps packaged with PyInstaller are occasionally flagged by mistake ("false positive"). We use the
"one folder" mode and no compression tricks, which keeps this rare. If it happens, the file can be
submitted to the antivirus vendor as a false positive.

## Changing the logo

Edit `src/frmt_cnvrtr/assets/icon.svg`, then rebuild the Windows icon file:

```powershell
.\.venv\Scripts\python.exe tools\make_icon.py
```
