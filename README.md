# PC Tune

A small app for CachyOS with five optional changes and an undo button:

- **Performance power profile:** favors speed, but uses more power and makes more heat.
- **bpfland CPU scheduler:** may keep apps responsive when the processor is busy. Turns off when you restart.
- **Faster CPU boost after waiting (Intel):** briefly raises the processor's minimum speed after disk or other I/O waits. Uses more power and turns off when you restart.
- **Lower Wi-Fi delay:** turns off Wi-Fi power saving. This may reduce lag, but won't make your internet plan faster. Uses more battery and may reset when you reconnect or restart.
- **Weekly package cleanup:** removes old downloaded packages to save disk space. Undo can't bring back removed files.

It does not lower RAM usage, and speed gains vary. The automated tests use fake settings;
the real changes haven't been fully tested yet. Try one option at a time.
Read the code before you run it.

## Install

1. Install what the app needs:

   ```bash
   sudo pacman -S --needed python python-gobject gtk4 polkit power-profiles-daemon scx-scheds scx-tools pacman-contrib iw
   ```

   If pacman reports a conflict (for example with `tuned-ppd`), answer **no** to replacing
   anything. Remove the conflicting package from the command and try again. An option may
   show as "unavailable" or fail if its tool is missing.

2. On this page, click **Code → Download ZIP**, then extract it.
3. Open a terminal in the extracted folder and run this. Don't use `sudo`:

   ```bash
   sh install.sh
   ```

4. Open **PC Tune** from your app menu.

Every option except the power profile asks for your password, once per option.

## Uninstall

Click **Undo changes** in the app first, then run:

```bash
rm -r "${XDG_DATA_HOME:-$HOME/.local/share}/pc-tune" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/local.pctune.App.desktop"
```

## Test

```bash
python3 test_pc_tune.py
```

The tests don't change any system settings.
