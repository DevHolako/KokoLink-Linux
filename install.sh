#!/bin/bash
set -e

echo "=== Kokoro TTS & Speech-Dispatcher Installer ==="

# Check package manager
for cmd in pacman yay; do
    if command -v $cmd &> /dev/null; then
        SYSTEM_PKG_MGR=$cmd
    fi
done

if [ -z "$SYSTEM_PKG_MGR" ]; then
    echo "Error: Neither pacman nor yay was found. This installer is designed for Arch Linux."
    exit 1
fi

echo "Installing system packages (espeak-ng, speech-dispatcher)..."
if [ "$SYSTEM_PKG_MGR" = "yay" ]; then
    yay -S --needed --noconfirm espeak-ng speech-dispatcher python312
else
    sudo pacman -S --needed --noconfirm espeak-ng speech-dispatcher python312
fi

# Prepare target directory
TARGET_DIR="$HOME/kokoro"
echo "Preparing target directory at $TARGET_DIR..."
mkdir -p "$TARGET_DIR"

# Build Python 3.12 venv
if [ ! -d "$TARGET_DIR/venv" ]; then
    echo "Creating Python 3.12 virtual environment..."
    python3.12 -m venv "$TARGET_DIR/venv"
fi

echo "Installing python packages (kokoro, soundfile, torch)..."
"$TARGET_DIR/venv/bin/pip" install --upgrade pip
"$TARGET_DIR/venv/bin/pip" install kokoro soundfile torch

# Copy python scripts
echo "Copying application scripts..."
cp kokoro_server.py "$TARGET_DIR/"
cp speak.py "$TARGET_DIR/"
cp kokoro_tray.py "$TARGET_DIR/"
cp test_voices.py "$TARGET_DIR/"

# Copy systemd configuration
echo "Configuring systemd user service..."
mkdir -p "$HOME/.config/systemd/user"
cp kokoro.service "$HOME/.config/systemd/user/"

# Copy autostart entry
echo "Configuring desktop autostart..."
mkdir -p "$HOME/.config/autostart"
cp kokoro-tray.desktop "$HOME/.config/autostart/"

# Copy speech-dispatcher configuration
echo "Configuring speech-dispatcher module..."
mkdir -p "$HOME/.config/speech-dispatcher/modules"
cp kokoro-generic.conf "$HOME/.config/speech-dispatcher/modules/"

# Integrate with speechd.conf
SPEECHD_CONF="$HOME/.config/speech-dispatcher/speechd.conf"
if [ ! -f "$SPEECHD_CONF" ]; then
    echo "Creating speechd.conf..."
    mkdir -p "$(dirname "$SPEECHD_CONF")"
    echo 'Include "clients/*.conf"' > "$SPEECHD_CONF"
fi

if ! grep -q "kokoro-generic" "$SPEECHD_CONF"; then
    echo "Registering kokoro-generic in speechd.conf..."
    # Set default module to kokoro-generic
    if grep -q "DefaultModule" "$SPEECHD_CONF"; then
        sed -i 's/^\s*DefaultModule.*/DefaultModule kokoro-generic/' "$SPEECHD_CONF"
    else
        echo 'DefaultModule kokoro-generic' >> "$SPEECHD_CONF"
    fi
    echo 'AddModule "kokoro-generic" "sd_generic" "kokoro-generic.conf"' >> "$SPEECHD_CONF"
fi

# Reload systemd and start daemon
echo "Starting Kokoro daemon service..."
systemctl --user daemon-reload
systemctl --user enable --now kokoro.service

# Restart speech-dispatcher
echo "Restarting speech-dispatcher..."
systemctl --user restart speech-dispatcher.service speech-dispatcher.socket || true

# Pre-cache standard weights
echo "Downloading standard model weights (hexgrad/Kokoro-82M)..."
"$TARGET_DIR/venv/bin/python" -c "from kokoro import KPipeline; KPipeline(lang_code='a')"

echo "=== Installation complete! ==="
echo "The tray app has been registered to start automatically at login."
echo "To run the selector window now, execute:"
echo "python ~/kokoro/kokoro_tray.py &"
