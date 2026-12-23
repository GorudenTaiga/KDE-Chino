#!/usr/bin/env bash
# Apply KDE Plasma 6 Kawaii Rice — Catppuccin Mocha Sapphire + Kafuu Chino
set -euo pipefail

APPLY_LAYOUT=0
if [ "${1:-}" = "--layout" ]; then
    APPLY_LAYOUT=1
fi

echo "==> Menerapkan tema Catppuccin Mocha Sapphire, Kvantum, Klassy, Tela Circle Blue, & Fonts..."

# 1. Color scheme & Icon theme
if command -v plasma-apply-colorscheme >/dev/null 2>&1; then
    plasma-apply-colorscheme CatppuccinMochaSapphire || true
fi
kwriteconfig6 --file kdeglobals --group Icons --key Theme Tela-circle-blue-dark

# 2. Fonts (Nunito rounded UI + JetBrainsMono Nerd Font monospace)
kwriteconfig6 --file kdeglobals --group General --key font "Nunito,10,-1,5,400,0,0,0,0,0"
kwriteconfig6 --file kdeglobals --group General --key menuFont "Nunito,10,-1,5,400,0,0,0,0,0"
kwriteconfig6 --file kdeglobals --group General --key toolBarFont "Nunito,10,-1,5,400,0,0,0,0,0"
kwriteconfig6 --file kdeglobals --group General --key smallestReadableFont "Nunito,8,-1,5,400,0,0,0,0,0"
kwriteconfig6 --file kdeglobals --group WM --key activeFont "Nunito,10,-1,5,600,0,0,0,0,0"
kwriteconfig6 --file kdeglobals --group General --key fixed "JetBrainsMono Nerd Font,10,-1,5,400,0,0,0,0,0"

# 3. Kvantum application style (Catppuccin Mocha Sapphire + frosted glass)
if [ -d "$HOME/.config/Kvantum/catppuccin-mocha-sapphire" ]; then
    mkdir -p "$HOME/.config/Kvantum"
    cat > "$HOME/.config/Kvantum/kvantum.kvconfig" <<'EOF'
[General]
theme=catppuccin-mocha-sapphire
EOF
fi
kwriteconfig6 --file kdeglobals --group KDE --key widgetStyle kvantum

# 4. Klassy window decoration (rounded corners + subtle sapphire active border)
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSizeAuto false
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSize Normal
if [ -f /usr/lib/qt6/plugins/org.kde.kdecoration3/org.kde.klassy.so ] || [ -f /usr/lib/qt6/plugins/org.kde.kdecoration2/org.kde.klassy.so ] || pacman -Q klassy-bin >/dev/null 2>&1 || pacman -Q klassy >/dev/null 2>&1; then
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key library org.kde.klassy
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key theme Klassy
    kwriteconfig6 --file klassyrc --group Common --key CornerRadius 12
    kwriteconfig6 --file klassyrc --group Windeco --key ActiveOutlineUseAccentColor true
    kwriteconfig6 --file klassyrc --group Windeco --key DrawBorderOnMaximizedWindows false
    kwriteconfig6 --file klassyrc --group TitleBarOpacity --key ActiveTitleBarOpacity 82
    kwriteconfig6 --file klassyrc --group TitleBarOpacity --key InactiveTitleBarOpacity 72
fi

# 5. KWin Blur, Background Contrast (Krohnkite disabled by default so windows behave normally)
kwriteconfig6 --file kwinrc --group Plugins --key blurEnabled true
kwriteconfig6 --file kwinrc --group Plugins --key contrastEnabled true
kwriteconfig6 --file kwinrc --group Effect-blur --key BlurStrength 10
kwriteconfig6 --file kwinrc --group Effect-blur --key NoiseStrength 1
kwriteconfig6 --file kwinrc --group Plugins --key krohnkiteEnabled false
kwriteconfig6 --file kwinrc --group Script-krohnkite --key screenGapTop 8
kwriteconfig6 --file kwinrc --group Script-krohnkite --key screenGapBottom 8
kwriteconfig6 --file kwinrc --group Script-krohnkite --key screenGapLeft 8
kwriteconfig6 --file kwinrc --group Script-krohnkite --key screenGapRight 8
kwriteconfig6 --file kwinrc --group Script-krohnkite --key screenGapBetween 8
kwriteconfig6 --file kwinrc --group Script-krohnkite --key tileLayoutEnabled true
kwriteconfig6 --file kwinrc --group Script-krohnkite --key monocleLayoutEnabled true
kwriteconfig6 --file kwinrc --group Script-krohnkite --key floatingLayoutEnabled false
kwriteconfig6 --file kwinrc --group Script-krohnkite --key tiledWindowsLayer 1
kwriteconfig6 --file kwinrc --group Script-krohnkite --key floatedWindowsLayer 1
kwriteconfig6 --file kwinrc --group Script-krohnkite --key keepTilingOnDrag false
kwriteconfig6 --file kwinrc --group Script-krohnkite --key monocleMaximize false
kwriteconfig6 --file kwinrc --group Script-krohnkite --key enableTileLayout --delete
kwriteconfig6 --file kwinrc --group Script-krohnkite --key enableMonocleLayout --delete
kwriteconfig6 --file kwinrc --group Script-krohnkite --key enableFloatingLayout --delete

# 6. Default Konsole / Terminal hint -> Kitty
kwriteconfig6 --file kdeglobals --group General --key TerminalApplication kitty
kwriteconfig6 --file kdeglobals --group General --key TerminalService kitty.desktop

# 7. Lock Screen wallpaper (Chino 16:10 crisp static)
LOCK_IMG="$HOME/Pictures/Wallpapers/chino-kafuu-mocha-16x10.png"
if [ -f "$LOCK_IMG" ]; then
    kwriteconfig6 --file kscreenlockerrc --group Greeter --group Wallpaper --group org.kde.image --group General --key Image "file://$LOCK_IMG"
fi

# 8. Desktop Wallpaper (Smart Video Wallpaper Reborn -> Chino live MP4, fallback static HD)
VIDEO_FILE="$HOME/Pictures/Wallpapers/chino-kafuu-live.mp4"
VIDEO_PLUGIN_ID=""
for dir in /usr/share/plasma/wallpapers ~/.local/share/plasma/wallpapers; do
    [ -d "$dir" ] || continue
    for sub in "$dir"/*smart*video*wallpaper* "$dir"/*video*wallpaper*reborn*; do
        if [ -d "$sub" ]; then
            VIDEO_PLUGIN_ID="$(basename "$sub")"
            break 2
        fi
    done
done

if [ -n "$VIDEO_PLUGIN_ID" ] && [ -f "$VIDEO_FILE" ] && command -v qdbus6 >/dev/null 2>&1; then
    echo "==> Memasang Smart Video Wallpaper Reborn ($VIDEO_PLUGIN_ID) -> $VIDEO_FILE"
    VIDEO_JSON_JS_STR="$(python3 -c 'import json,sys; payload=[{"filename":"file://"+sys.argv[1],"enabled":True,"duration":0,"customDuration":0,"playbackRate":1.0,"loop":False}]; print(json.dumps(json.dumps(payload)))' "$VIDEO_FILE")"
    qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "
var allDesktops = desktops();
for (var i = 0; i < allDesktops.length; i++) {
    var d = allDesktops[i];
    d.wallpaperPlugin = '${VIDEO_PLUGIN_ID}';
    d.currentConfigGroup = ['Wallpaper', '${VIDEO_PLUGIN_ID}', 'General'];
    d.writeConfig('VideoUrls', ${VIDEO_JSON_JS_STR});
    d.writeConfig('MuteMode', 5);
    d.writeConfig('Volume', 0);
    d.writeConfig('PauseMode', 1);
    d.writeConfig('BlurMode', 0);
    d.writeConfig('FillMode', 2);
}
" || echo "WARN: gagal apply via qdbus6 — silakan pilih manual di Configure Desktop and Wallpaper."
elif [ -f "$LOCK_IMG" ] && command -v plasma-apply-wallpaperimage >/dev/null 2>&1; then
    plasma-apply-wallpaperimage "$LOCK_IMG" || true
fi

# 9. Optional Hybrid Layout (Top Floating Bar + Panel Colorizer + Bottom Floating Dock)
if [ "$APPLY_LAYOUT" -eq 1 ] && command -v qdbus6 >/dev/null 2>&1; then
    echo "==> Menerapkan layout Hybrid Modern Kawaii (Floating Top Bar + Bottom Dock)..."
    PANEL_COLORIZER_ID=""
    for dir in /usr/share/plasma/plasmoids ~/.local/share/plasma/plasmoids; do
        [ -d "$dir" ] || continue
        for sub in "$dir"/*panel*colorizer*; do
            if [ -d "$sub" ]; then
                PANEL_COLORIZER_ID="$(basename "$sub")"
                break 2
            fi
        done
    done
    qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "
var existing = panels();
for (var i = 0; i < existing.length; i++) {
    existing[i].remove();
}

// Top Floating Bar
var top = new Panel('org.kde.panel');
top.location = 'top';
top.height = 34;
top.floating = true;
top.lengthMode = 'fill';
top.alignment = 'center';

top.addWidget('org.kde.plasma.kickoff');
top.addWidget('org.kde.plasma.pager');
top.addWidget('org.kde.plasma.marginsseparator');
top.addWidget('org.kde.plasma.panelspacer');
var clock = top.addWidget('org.kde.plasma.digitalclock');
clock.currentConfigGroup = ['Appearance'];
clock.writeConfig('showDate', true);
clock.writeConfig('dateFormat', 'shortDate');
top.addWidget('org.kde.plasma.panelspacer');
top.addWidget('org.kde.plasma.mediacontroller');
top.addWidget('org.kde.plasma.systemtray');
if ('${PANEL_COLORIZER_ID}' !== '') {
    top.addWidget('${PANEL_COLORIZER_ID}');
}

// Bottom Floating Dock
var dock = new Panel('org.kde.panel');
dock.location = 'bottom';
dock.height = 56;
dock.floating = true;
dock.lengthMode = 'fit';
dock.alignment = 'center';
dock.hiding = 'dodgewindows';

var tasks = dock.addWidget('org.kde.plasma.icontasks');
tasks.currentConfigGroup = ['General'];
tasks.writeConfig('launchers', [
    'applications:kitty.desktop',
    'applications:code-oss.desktop',
    'applications:chromium.desktop',
    'applications:org.kde.dolphin.desktop',
    'applications:vesktop.desktop',
    'applications:opencode-desktop.desktop'
]);
if ('${PANEL_COLORIZER_ID}' !== '') {
    dock.addWidget('${PANEL_COLORIZER_ID}');
}
" || echo "WARN: gagal membuat layout panel via qdbus6."
fi

# 10. Reload KWin config live if running
if command -v qdbus6 >/dev/null 2>&1; then
    qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
fi

echo "==> Selesai! Log out & log in ulang untuk hasil Klassy, Kvantum, Krohnkite, dan Panel yang maksimal."
