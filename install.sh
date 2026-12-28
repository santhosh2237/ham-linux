#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
APP_DIR="$DATA_HOME/ham"
SOURCE_DIR="$APP_DIR/source"
BIN_DIR="$HOME/.local/bin"
APP_LIST_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Ham needs Python 3.10 or newer. Install Python 3 and try again." >&2
    exit 1
fi

if ! python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 10))'; then
    echo "Ham needs Python 3.10 or newer. Upgrade Python 3 and try again." >&2
    exit 1
fi

if ! python3 -c 'import tkinter' >/dev/null 2>&1; then
    echo "Ham needs Python Tk support for its desktop window." >&2
    echo "Install your distribution's python3-tk package, then run this installer again." >&2
    exit 1
fi

mkdir -p "$SOURCE_DIR" "$BIN_DIR" "$APP_LIST_DIR" "$ICON_DIR"
cp -R "$SCRIPT_DIR/ham_linux" "$SOURCE_DIR/"
cp "$SCRIPT_DIR/pyproject.toml" "$SOURCE_DIR/"

if [ ! -x "$APP_DIR/venv/bin/python" ]; then
    python3 -m venv "$APP_DIR/venv"
fi
"$APP_DIR/venv/bin/python" -m pip install --upgrade "$SOURCE_DIR[voice]"
if ! "$APP_DIR/venv/bin/python" -c 'import sounddevice' >/dev/null 2>&1; then
    echo "Ham is installed, but microphone input needs your distribution's PortAudio runtime." >&2
    echo "Install the package commonly named libportaudio2 or portaudio, then restart Ham." >&2
fi

cp "$SCRIPT_DIR/ham.svg" "$ICON_DIR/ham.svg"

python3 - "$APP_DIR/venv/bin/ham" "$BIN_DIR/ham-app" "$APP_LIST_DIR/ham.desktop" <<'PY'
import shlex
import sys
from pathlib import Path

binary, launcher_path, desktop_path = sys.argv[1:]
Path(launcher_path).write_text(
    "#!/bin/sh\nexec " + shlex.quote(binary) + " desktop\n",
    encoding="utf-8",
)
Path(launcher_path).chmod(0o755)
launcher = launcher_path.replace("\\", "\\\\").replace('"', '\\"')
desktop_file = Path(desktop_path)
desktop_file.write_text(
    "[Desktop Entry]\n"
    "Type=Application\n"
    "Name=Ham\n"
    "Comment=Voice-controlled Linux desktop assistant\n"
    f'Exec="{launcher}"\n'
    "Icon=ham\n"
    "Terminal=false\n"
    "Categories=Utility;Accessibility;\n"
    "StartupNotify=true\n",
    encoding="utf-8",
)
PY

echo "Ham is installed. Open it from your applications menu, or run: $BIN_DIR/ham-app"
