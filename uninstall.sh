#!/bin/sh
set -eu

DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
rm -f "$HOME/.local/bin/ham-app" "$DATA_HOME/applications/ham.desktop"
rm -f "$DATA_HOME/icons/hicolor/scalable/apps/ham.svg"
rm -rf "$DATA_HOME/ham"
echo "Ham was removed. Your settings in ${XDG_CONFIG_HOME:-"$HOME/.config"}/ham were kept."
