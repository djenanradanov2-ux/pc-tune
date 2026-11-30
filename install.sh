#!/bin/sh
# Adds PC Tune to your app menu. No root needed.
set -eu
data="${XDG_DATA_HOME:-$HOME/.local/share}"
install -Dm755 "$(dirname "$0")/pc_tune.py" "$data/pc-tune/pc_tune.py"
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
