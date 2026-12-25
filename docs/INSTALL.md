# Installing seanc-has

seanc-has is a research prototype produced for a Trinity College Dublin MSc dissertation.
It is **not** signed with a commercial code-signing certificate, because those cost several
hundred euro a year. Your operating system will therefore warn you the first time you open
it. The steps below get past that warning. It is a one-time thing per machine.

The app works entirely offline. It never sends your documents anywhere.

---

## macOS

Download the file that matches your Mac:

- **Apple Silicon** (M1/M2/M3/M4 — Apple menu → About This Mac says "Apple M…"):
  `seanc-has-<version>-macos-arm64.dmg`
- **Intel** (About This Mac says "Intel"): `seanc-has-<version>-macos-x86_64.dmg`

1. Double-click the `.dmg`.
2. Drag the **seanc-has** icon onto the **Applications** folder.
3. Open **Applications** and double-click **seanc-has**.
4. macOS will say *"seanc-has" Not Opened*. Click **Done**.
5. Open **System Settings → Privacy & Security**. Scroll down to **Security**.
   You will see *"seanc-has" was blocked to protect your Mac*. Click **Open Anyway**.
6. Confirm with Touch ID or your password, then click **Open Anyway** once more.

The app now opens normally every time.

**If it says "seanc-has is damaged and can't be opened":** open **Terminal**
(Applications → Utilities) and paste this line, then press Return:

```
xattr -dr com.apple.quarantine /Applications/seanc-has.app
```

Then open the app again.

**Or, skip the manual steps entirely:**

```bash
curl -fsSL https://raw.githubusercontent.com/saieeshward/Dissertation/main/install.sh | bash
```

---

## Windows 10 / 11

Download `seanc-has-<version>-windows-x64-setup.exe`.

1. Double-click it.
2. A blue **"Windows protected your PC"** box appears. Click the small **More info**
   link, then click **Run anyway**.
3. Click through the installer. It installs for your user account only, so it will
   **not** ask for an administrator password.
4. If your PC does not already have Microsoft's WebView2 component, the installer
   fetches and installs it automatically. This needs an internet connection the
   first time only, and takes under a minute. (Windows 11 already has it.)
5. seanc-has appears in the Start Menu.

**Or, from PowerShell:**

```powershell
irm https://raw.githubusercontent.com/saieeshward/Dissertation/main/install.ps1 | iex
```

---

## Linux (x86_64)

Download `seanc-has-<version>-linux-x86_64.AppImage`.

1. Right-click the file → **Properties** → **Permissions** →
   tick **Allow executing file as program**. (Or in a terminal:
   `chmod +x seanc-has-*.AppImage`)
2. Double-click it.

If nothing happens, run it from a terminal to see the error:

```
./seanc-has-<version>-linux-x86_64.AppImage
```

If that reports a FUSE error, use:

```
./seanc-has-<version>-linux-x86_64.AppImage --appimage-extract-and-run
```

**Or, skip the manual steps entirely:**

```bash
curl -fsSL https://raw.githubusercontent.com/saieeshward/Dissertation/main/install.sh | bash
```

---

## Uninstalling

- **macOS** — drag `seanc-has` from Applications to the Trash.
- **Windows** — Settings → Apps → Installed apps → seanc-has → Uninstall.
- **Linux** — delete the `.AppImage` file (or `~/.local/bin/seanc-has` if installed via `install.sh`).

Your documents and version history are stored inside the folders you opened with
the app (in a hidden `.sean` folder) and are never removed by uninstalling.
