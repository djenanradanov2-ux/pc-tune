#!/bin/sh
# Installs or updates PC Tune. Uses sudo only to install missing packages.
set -eu

# Everything is in main, so a partly downloaded script does nothing.
main() {
    if [ "$(id -u)" -eq 0 ]; then
        echo "Run this without sudo." >&2
        exit 1
    fi
    if ! command -v pacman >/dev/null; then
        echo "PC Tune is made for CachyOS, and pacman wasn't found." >&2
        exit 1
    fi

    temporary=$(mktemp -d)
    trap 'rm -rf "$temporary"' EXIT
    case "$0" in
        # Run from a downloaded folder. When piped, $0 is "sh", so files in the
        # current folder are never used by mistake.
        install.sh | */install.sh) app="$(dirname "$0")/pc_tune.py" ;;
        *)
            app="$temporary/pc_tune.py"
            curl -fsSL --proto '=https' -o "$app" \
                https://raw.githubusercontent.com/djenanradanov2-ux/pc-tune/main/pc_tune.py
            ;;
    esac

    # pacman -T also accepts replacements, such as tuned-ppd for power-profiles-daemon.
    missing=$(pacman -T python python-gobject gtk4 polkit power-profiles-daemon \
        scx-scheds scx-tools pacman-contrib iw) || true
    if [ -n "$missing" ]; then
        echo "Installing missing packages:" $missing
        # When piped, stdin is this script, so pacman's questions must use the terminal.
        # shellcheck disable=SC2086
        sudo pacman -S --needed $missing </dev/tty ||
            echo "Some packages weren't installed. PC Tune may not open, or some options may not work." >&2
    fi

    data="${XDG_DATA_HOME:-$HOME/.local/share}"
    install -Dm755 "$app" "$data/pc-tune/pc_tune.py"
    mkdir -p "$data/applications"
    cat > "$data/applications/local.pctune.App.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=PC Tune
Comment=Optimize this PC
Exec=/usr/bin/python3 "$data/pc-tune/pc_tune.py"
Icon=preferences-system
Categories=System;
DESKTOP
    echo "Installed. Open PC Tune from your app menu."
}

main
