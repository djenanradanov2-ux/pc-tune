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

## Install or update

Run this in a terminal, without `sudo`:

```bash
curl -fsSL https://raw.githubusercontent.com/djenanradanov2-ux/pc-tune/main/install.sh | sh
```

It downloads PC Tune and adds it to your app menu. If any packages it needs are missing, it
shows them and asks for your password, and pacman asks before installing them. If pacman asks
to replace a package, answer **no**. PC Tune may then not open, or some options may not work.

Then open **PC Tune** from your app menu. To update it, close the app and run the same command.

You can read [install.sh](install.sh) before you run it. To install from a copy you've
already downloaded, run `sh install.sh` in its folder.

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
