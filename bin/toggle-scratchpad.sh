#!/usr/bin/env bash
# Toggle or launch Quake-style drop-down Kitty scratchpad on KDE Plasma Wayland
set -euo pipefail

CLASS_NAME="kitty-scratchpad"

if command -v kdotool >/dev/null 2>&1; then
    WID=$(kdotool search --class "$CLASS_NAME" 2>/dev/null | head -n 1 || true)
    if [ -n "$WID" ]; then
        ACTIVE=$(kdotool getactivewindow 2>/dev/null || true)
        if [ "$ACTIVE" = "$WID" ]; then
            kdotool windowminimize "$WID" 2>/dev/null || true
        else
            kdotool windowactivate "$WID" 2>/dev/null || true
        fi
        exit 0
    fi
fi

# Fallback via KWin Scripting if kdotool is not installed
if pgrep -f "kitty --class $CLASS_NAME" >/dev/null 2>&1 && command -v qdbus6 >/dev/null 2>&1; then
    JS=$(mktemp /tmp/kwin-scratch-XXXX.js)
    cat > "$JS" <<'EOF'
(function () {
    const clients = workspace.windowList();
    for (let i = 0; i < clients.length; ++i) {
        const w = clients[i];
        if (w.resourceClass === "kitty-scratchpad" || w.resourceName === "kitty-scratchpad") {
            if (workspace.activeWindow === w) {
                w.minimized = true;
            } else {
                w.minimized = false;
                workspace.activeWindow = w;
            }
            return;
        }
    }
})();
EOF
    qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.loadScript "$JS" "chino-scratch" >/dev/null 2>&1 || true
    qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.start 2>/dev/null || true
    sleep 0.25
    qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript "chino-scratch" >/dev/null 2>&1 || true
    rm -f "$JS"
    exit 0
fi

nohup kitty --class "$CLASS_NAME" --title "Chino Scratchpad" >/dev/null 2>&1 &
