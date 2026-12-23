#!/usr/bin/env python3
"""Generate custom Kafuu Chino Rabbit House frosted-glass themes (Mocha Night + Latte Day)
for Vesktop/Vencord with embedded WebP base64 wallpapers & Home icon avatar,
optional KDE Better Blur DX translucency overlay, curated Vencord plugin styles,
and automatic plugin configuration."""
import base64
import json
import re
import subprocess
import tempfile
from pathlib import Path

WP_MOCHA_SRC = Path.home() / "Pictures/Wallpapers/chino-kafuu-mocha-16x10.png"
WP_LATTE_SRC = Path.home() / "Pictures/Wallpapers/chino-kafuu-2k.png"
AVATAR_SRC = Path.home() / ".config/fastfetch/chino-logo.png"
THEME_DIR = Path.home() / ".config/vesktop/themes"
VESKTOP_APP_SETTINGS = Path.home() / ".config/vesktop/settings.json"
SETTINGS_FILE = Path.home() / ".config/vesktop/settings/settings.json"
QUICK_CSS_FILE = Path.home() / ".config/vesktop/settings/quickCss.css"
STATE_FILE = Path.home() / ".config/chino-theme-state"
CATPPUCCIN_CSS = THEME_DIR / "catppuccin-mocha-sapphire.theme.css"

OUT_MOCHA_CSS = THEME_DIR / "chino-rabbit-house.theme.css"
OUT_LATTE_CSS = THEME_DIR / "chino-rabbit-house-latte.theme.css"
OUT_LATTE_LIVE = THEME_DIR / ".chino-latte-live.css"
OUT_BLUR_LIVE = THEME_DIR / ".chino-blur-live.css"

CSS_TEMPLATE = r"""/**
 * @name Chino Rabbit House
 * @description Kafuu Chino (Gochiusa) frosted-glass floating UI theme with embedded wallpaper, Catppuccin Mocha/Latte Sapphire accents, custom Home avatar, and Visual Refresh polish.
 * @author Custom Chino Rice
 * @version 2.0.0
 */

:root {
  --font-primary: "Nunito", "gg sans", "Noto Sans", sans-serif !important;
  --font-display: "Nunito", "gg sans", "Noto Sans", sans-serif !important;
  --font-headline: "Nunito", "gg sans", "Noto Sans", sans-serif !important;
  --font-code: "JetBrainsMono Nerd Font", "gg mono", monospace !important;

  --chino-bg-image: url("data:image/webp;base64,__BG_B64__");
  --chino-avatar: url("data:image/webp;base64,__AVATAR_B64__");

  --chino-crust: #11111b;
  --chino-panel-solid: #181825;
  --chino-panel-elevated: #1e1e2e;
  --chino-surface-higher: #2b2b3b;
  --chino-surface-highest: #313244;
  --chino-text: #cdd6f4;
  --chino-subtext: #a6adc8;
  --chino-muted: #7f849c;
  --chino-badge-ink: #11111b;

  --chino-glass-panel: rgba(24, 24, 37, 0.72);
  --chino-glass-strong: rgba(24, 24, 37, 0.84);
  --chino-glass-popout: rgba(24, 24, 37, 0.94);
  --chino-glass-input: rgba(17, 17, 27, 0.76);
  --chino-titlebar-bg: rgba(17, 17, 27, 0.68);
  --chino-settings-bg: rgba(24, 24, 37, 0.92);
  --chino-embed-bg: rgba(24, 24, 37, 0.72);
  --chino-code-bg: rgba(17, 17, 27, 0.78);
  --chino-reaction-bg: rgba(49, 50, 68, 0.56);
  --chino-msg-hover: rgba(49, 50, 68, 0.42);
  --chino-counter-bg: rgba(17, 17, 27, 0.90);
  --chino-backdrop-veil:
    radial-gradient(circle at 82% 28%, rgba(116, 199, 236, 0.10), transparent 46%),
    linear-gradient(125deg, rgba(17, 17, 27, 0.56) 0%, rgba(24, 24, 37, 0.42) 55%, rgba(17, 17, 27, 0.52) 100%);
  --chino-bg-opacity: 1;
  --chino-inset-glint: rgba(255, 255, 255, 0.08);
  --chino-shadow-color: rgba(0, 0, 0, 0.34);

  --chino-border: rgba(116, 199, 236, 0.24);
  --chino-border-soft: rgba(180, 190, 254, 0.16);
  --chino-border-glow: rgba(116, 199, 236, 0.65);
  --chino-sapphire: #74c7ec;
  --chino-sky: #89dceb;
  --chino-lavender: #b4befe;
  --chino-pink: #f5c2e7;
  --chino-peach: #fab387;
  --chino-red: #f38ba8;
  --chino-accent-soft: rgba(116, 199, 236, 0.24);
  --chino-accent-tint: rgba(116, 199, 236, 0.14);
  --chino-lavender-tint: rgba(180, 190, 254, 0.12);
  --chino-radius: 16px;
  --chino-radius-sm: 11px;
  --chino-gap: 8px;
}

/* ================================================================
   1. Full-Window Kafuu Chino Wallpaper Backdrop
   ================================================================ */
body,
#app-mount {
  background: var(--chino-crust) !important;
}

#app-mount::before {
  content: "";
  position: fixed;
  inset: 0;
  z-index: 0;
  /* Wallpaper is pre-blurred once in WebP for silky-smooth 260Hz performance (zero live GPU blur cost!) */
  background-image: var(--chino-bg-image);
  background-size: cover;
  background-position: 62% center;
  background-repeat: no-repeat;
  opacity: var(--chino-bg-opacity);
  pointer-events: none;
}

#app-mount::after {
  content: "";
  position: fixed;
  inset: 0;
  z-index: 0;
  background: var(--chino-backdrop-veil);
  pointer-events: none;
}

#app-mount > * {
  position: relative;
  z-index: 1;
}

/* Make base structural wrappers transparent so wallpaper breathes through */
[class*="appAsidePanelWrapper_"],
[class*="notAppAsidePanel_"],
[class*="app_"][class*="fixClipping_"],
[class*="app_"] > [class*="bg_"],
[class*="layers_"],
[class*="layer_"],
[class*="baseLayer_"],
[class*="base_"],
[class*="content_"][class*="container_"],
[class*="page_"],
[class*="chat_"],
[class*="wrapper_"][class*="chat_"],
[class*="wrapper_"][class*="guilds_"],
[class*="sidebar_"],
[class*="scrollerBase_"]:not([role="listbox"]):not([role="menu"]):not([class*="datePickerContainer_"]):not([class*="popout_"]):not([class*="listbox_"]),
[class*="container_"][class*="tabBody_"],
[class*="peopleColumn_"],
[class*="nowPlayingColumn_"],
[class*="scroller_"][class*="members_"],
[class*="membersWrap_"],
[class*="members_"],
[class*="container_"][class*="header_"],
[class*="wrapper_"][class*="callContainer_"],
[class*="container_"][class*="themed_"] {
  background-color: transparent !important;
  background: transparent !important;
}

/* Override Discord Visual Refresh opaque surface variables */
.visual-refresh,
.theme-dark,
.theme-light {
  --bg-base-primary: transparent !important;
  --bg-base-secondary: transparent !important;
  --bg-base-tertiary: transparent !important;
  --background-base-lowest: transparent !important;
  --background-base-lower: transparent !important;
  --background-base-low: var(--chino-glass-panel) !important;
  --background-surface-high: var(--chino-glass-strong) !important;
  --background-surface-higher: var(--chino-reaction-bg) !important;
  --background-surface-highest: var(--chino-reaction-bg) !important;
  --background-floating: var(--chino-glass-popout) !important;
  --modal-background: var(--chino-glass-popout) !important;
  --modal-footer-background: var(--chino-panel-solid) !important;
  --background-primary: transparent !important;
  --background-secondary: transparent !important;
  --background-secondary-alt: transparent !important;
  --background-tertiary: transparent !important;
  --channeltextarea-background: var(--chino-glass-input) !important;
  --chat-background-default: transparent !important;
  --home-background: transparent !important;
  --scrollbar-auto-thumb: var(--chino-accent-soft) !important;
  --scrollbar-auto-track: transparent !important;
  --scrollbar-thin-thumb: var(--chino-accent-soft) !important;
  --scrollbar-thin-track: transparent !important;
}

/* ================================================================
   2. Top Title Bar (Clean, strictly scoped — zero duplicate badges!)
   ================================================================ */
div[class*="base_"] > div[class*="bar_"]:has([class*="trailing_"]),
div[class*="titleBar_"] {
  background: var(--chino-titlebar-bg) !important;
  border-bottom: 1px solid var(--chino-border-soft) !important;
}

/* ================================================================
   3. Floating Rounded Glass Panels
   ================================================================ */
/* Server Rail */
nav[class*="guilds_"] {
  margin: var(--chino-gap) 0 calc(var(--custom-app-panels-height, 0px) + var(--chino-gap) * 2) var(--chino-gap) !important;
  border-radius: var(--chino-radius) !important;
  background: var(--chino-glass-panel) !important;
  border: 1px solid var(--chino-border) !important;
  box-shadow: 0 8px 28px var(--chino-shadow-color), inset 0 1px 0 var(--chino-inset-glint) !important;
  padding-top: 4px !important;
}

/* Channel Sidebar */
[class*="sidebarList_"],
[class*="sidebarListRounded_"] {
  margin: var(--chino-gap) 0 calc(var(--custom-app-panels-height, 0px) + var(--chino-gap) * 2) var(--chino-gap) !important;
  padding-bottom: 0 !important;
  border-radius: var(--chino-radius) !important;
  background: var(--chino-glass-panel) !important;
  border: 1px solid var(--chino-border-soft) !important;
  box-shadow: 0 8px 28px var(--chino-shadow-color), inset 0 1px 0 var(--chino-inset-glint) !important;
  overflow: hidden !important;
}

/* Zero out inherited panel height inside guilds_ and sidebarList_ so children don't double-subtract/clip */
nav[class*="guilds_"] > *,
[class*="sidebarList_"] > *,
[class*="sidebarListRounded_"] > * {
  --custom-app-panels-height: 0px !important;
}

/* Bottom-left User / Voice / Activity / Quest / Spotify Panel
   - Matches Discord's original Visual Refresh unified card layout
   - Scoped opaque surface vars prevent server icons/borders bleeding through
   - Flush with the outer left & bottom edges of the guilds rail like official Discord */
section[class*="panels_"] {
  --bg-base-primary: var(--chino-panel-elevated) !important;
  --bg-base-secondary: var(--chino-panel-solid) !important;
  --bg-base-tertiary: var(--chino-crust) !important;
  --background-base-lowest: var(--chino-crust) !important;
  --background-base-lower: var(--chino-panel-solid) !important;
  --background-base-low: var(--chino-panel-solid) !important;
  --background-surface-high: var(--chino-panel-elevated) !important;
  --background-surface-higher: var(--chino-surface-higher) !important;
  --background-surface-highest: var(--chino-surface-highest) !important;
  --background-primary: var(--chino-panel-elevated) !important;
  --background-secondary: var(--chino-panel-solid) !important;
  --background-secondary-alt: var(--chino-panel-solid) !important;
  --background-tertiary: var(--chino-crust) !important;
  --background-floating: var(--chino-panel-solid) !important;
  --bg-surface-raised: var(--chino-panel-solid) !important;
  --bg-surface-overlay: var(--chino-panel-solid) !important;
  --border-subtle: var(--chino-border-soft) !important;
  --border-muted: var(--chino-surface-highest) !important;
  --background-mod-subtle: rgba(172, 176, 190, 0.25) !important;
  --background-mod-normal: rgba(172, 176, 190, 0.15) !important;
  --background-mod-strong: rgba(172, 176, 190, 0.45) !important;

  margin: 0 var(--chino-gap) var(--chino-gap) var(--chino-gap) !important;
  width: auto !important;
  left: 0 !important;
  right: 0 !important;
  bottom: 0 !important;
  background: var(--chino-panel-solid) !important;
  border: 1px solid var(--chino-border-soft) !important;
  border-radius: var(--radius-sm, 8px) !important;
  box-shadow: 0 8px 24px var(--chino-shadow-color) !important;
  overflow: visible !important;
  z-index: 5 !important;
}

/* Round outer corners cleanly while allowing Quest bar hover expansion above the panel */
section[class*="panels_"] > :first-child {
  border-top-left-radius: var(--radius-sm, 8px) !important;
  border-top-right-radius: var(--radius-sm, 8px) !important;
}

section[class*="panels_"] > :last-child {
  border-bottom-left-radius: var(--radius-sm, 8px) !important;
  border-bottom-right-radius: var(--radius-sm, 8px) !important;
}

/* Give the expanded Quest bar a solid opaque surface when hovered/focused so text & buttons stay readable */
[data-testid="quest-bar-container"]:hover [class*="contentExpanded_"],
[data-testid="quest-bar-container"]:focus-within [class*="contentExpanded_"] {
  background: var(--chino-panel-elevated) !important;
  border: 1px solid var(--chino-border) !important;
  border-bottom: 1px solid var(--chino-border-soft) !important;
  border-radius: var(--radius-sm, 8px) var(--radius-sm, 8px) 0 0 !important;
  box-shadow: 0 -10px 28px var(--chino-shadow-color) !important;
  box-sizing: border-box !important;
  z-index: 10 !important;
}

/* Keep Soundboard/action button icons bright (override Catppuccin #11111b on active buttons) */
.visual-refresh.theme-dark section[class*="panels_"] [class*="actionButtons_"] button[class*="button_"][class*="active_"],
.visual-refresh.theme-dark section[class*="panels_"] [class*="actionButtons_"] button[aria-label*="Soundboard" i] {
  color: var(--chino-text) !important;
}

.visual-refresh.theme-dark section[class*="panels_"] [class*="actionButtons_"] button[aria-label*="Soundboard" i] svg {
  color: var(--chino-text) !important;
  fill: currentColor !important;
}

/* Main Chat Content Panel */
[class*="chat_"] > [class*="content_"],
[class*="tabBody_"],
[class*="container_"][class*="homeContainer_"] {
  gap: var(--chino-gap) !important;
}

main[class*="chatContent_"] {
  margin: 0 var(--chino-gap) var(--chino-gap) var(--chino-gap) !important;
  border-radius: var(--chino-radius) !important;
  background: var(--chino-glass-panel) !important;
  border: 1px solid var(--chino-border-soft) !important;
  box-shadow: 0 10px 32px var(--chino-shadow-color), inset 0 1px 0 var(--chino-inset-glint) !important;
  overflow: hidden !important;
}

/* Chat / Friends Top Header Bar */
[class*="subtitleContainer_"],
section[class*="title_"][class*="container_"],
[class*="chat_"] > section[class*="container_"] {
  margin: var(--chino-gap) var(--chino-gap) 0 var(--chino-gap) !important;
  border-radius: var(--chino-radius) !important;
  background: var(--chino-glass-strong) !important;
  border: 1px solid var(--chino-border-soft) !important;
  box-shadow: 0 4px 18px var(--chino-shadow-color) !important;
}

/* Member List Right Panel */
[class*="membersWrap_"] {
  margin: 0 var(--chino-gap) var(--chino-gap) 0 !important;
  border-radius: var(--chino-radius) !important;
  background: var(--chino-glass-panel) !important;
  border: 1px solid var(--chino-border-soft) !important;
  box-shadow: 0 8px 28px var(--chino-shadow-color), inset 0 1px 0 var(--chino-inset-glint) !important;
  overflow: hidden !important;
}

/* Search Results Right Panel */
[class*="searchResultsWrap_"] {
  --background-base-lowest: var(--chino-panel-solid) !important;
  --background-base-lower: var(--chino-embed-bg) !important;
  --background-base-low: var(--chino-glass-panel) !important;
  --background-surface-high: var(--chino-panel-elevated) !important;
  margin: 0 var(--chino-gap) var(--chino-gap) 0 !important;
  border-radius: var(--chino-radius) !important;
  background: var(--chino-glass-panel) !important;
  border: 1px solid var(--chino-border-soft) !important;
  box-shadow: 0 8px 28px var(--chino-shadow-color), inset 0 1px 0 var(--chino-inset-glint) !important;
  overflow: hidden !important;
}

[class*="searchResultsWrap_"] [class*="searchHeader_"] {
  background: var(--chino-glass-strong) !important;
  border-bottom: 1px solid var(--chino-border-soft) !important;
}

[class*="searchResultsWrap_"] [class*="searchResult_"] {
  background: var(--chino-embed-bg) !important;
  border: 1px solid var(--chino-border-soft) !important;
  border-radius: 12px !important;
}

[class*="searchResultsWrap_"] [class*="buttonsContainer_"] > [class*="button_"] {
  background: var(--chino-panel-solid) !important;
  border: 1px solid var(--chino-border-soft) !important;
  border-radius: 6px !important;
}

[class*="searchResultsWrap_"] [class*="paginationDock_"] {
  background: var(--chino-glass-strong) !important;
  border-top: 1px solid var(--chino-border-soft) !important;
}

/* Friends / Home Columns */
[class*="peopleColumn_"],
[class*="nowPlayingColumn_"] {
  margin: var(--chino-gap) !important;
  border-radius: var(--chino-radius) !important;
  background: var(--chino-glass-panel) !important;
  border: 1px solid var(--chino-border-soft) !important;
  box-shadow: 0 8px 26px var(--chino-shadow-color) !important;
}

/* ================================================================
   4. Kafuu Chino Custom Home / DM Icon & Guild Rail Glow
   ================================================================ */
[data-list-item-id="guildsnav___home"] [class*="childWrapper_"] {
  background-image: var(--chino-avatar) !important;
  background-size: cover !important;
  background-position: center !important;
  background-color: transparent !important;
  border: 2px solid var(--chino-sapphire) !important;
  box-shadow: 0 0 14px var(--chino-accent-soft) !important;
  transition: transform 0.2s cubic-bezier(.22,1,.36,1), box-shadow 0.2s ease, border-radius 0.2s ease !important;
}

[data-list-item-id="guildsnav___home"] [class*="childWrapper_"] svg {
  opacity: 0 !important;
}

[data-list-item-id="guildsnav___home"]:hover [class*="childWrapper_"] {
  transform: scale(1.06);
  box-shadow: 0 0 20px var(--chino-border-glow) !important;
}

/* Glowing Sapphire -> Lavender Active Guild Pill */
[class*="pill_"] span[class*="item_"] {
  background: linear-gradient(180deg, var(--chino-sky), var(--chino-lavender)) !important;
  box-shadow: 0 0 10px var(--chino-accent-soft) !important;
}

/* Guild icon hover spring */
[class*="listItem_"] [class*="wrapper_"] svg,
[class*="listItem_"] [class*="icon_"] {
  transition: transform 0.18s cubic-bezier(.22,1,.36,1) !important;
}
[class*="listItem_"]:hover [class*="icon_"] {
  transform: scale(1.05);
}

/* Unread / mention badges */
[class*="numberBadge_"] {
  background: linear-gradient(135deg, var(--chino-pink), var(--chino-red)) !important;
  color: var(--chino-badge-ink) !important;
  font-weight: 800 !important;
  box-shadow: 0 0 10px rgba(243, 139, 168, 0.45) !important;
}

/* Vencord ReadAllNotificationsButton (.vc-ranb-button) styled as Sapphire glass pill */
.vc-ranb-button,
button.vc-ranb-button,
.vc-ranb-button > button {
  background: linear-gradient(135deg, var(--chino-accent-tint), var(--chino-lavender-tint)) !important;
  color: var(--chino-sapphire) !important;
  border: 1px solid var(--chino-border) !important;
  border-radius: 10px !important;
  padding: 5px 6px !important;
  line-height: 1.15 !important;
  text-align: center !important;
  font-family: var(--font-display) !important;
  font-size: 9px !important;
  font-weight: 800 !important;
  letter-spacing: 0.35px !important;
  text-transform: uppercase !important;
  box-shadow: 0 2px 10px var(--chino-accent-tint), inset 0 1px 0 var(--chino-inset-glint) !important;
  transition: transform 0.16s cubic-bezier(.22,1,.36,1), background 0.18s ease, box-shadow 0.18s ease, color 0.16s ease !important;
}

.vc-ranb-button:hover,
button.vc-ranb-button:hover,
.vc-ranb-button > button:hover {
  background: linear-gradient(135deg, var(--chino-sapphire), var(--chino-lavender)) !important;
  color: var(--chino-badge-ink) !important;
  border-color: var(--chino-sky) !important;
  box-shadow: 0 0 16px var(--chino-border-glow) !important;
  transform: scale(1.05) !important;
}

.vc-ranb-button:active,
button.vc-ranb-button:active {
  transform: scale(0.95) !important;
}

/* ================================================================
   5. Channels, Messages, Composer, Embeds & Code Blocks
   ================================================================ */
/* Channel items rounded pill + active gradient accent */
[class*="link_"][class*="wrapper_"] {
  border-radius: var(--chino-radius-sm) !important;
  transition: background-color 0.16s ease, transform 0.16s ease !important;
}

[class*="modeSelected_"] [class*="link_"] {
  background: linear-gradient(90deg, var(--chino-accent-soft), var(--chino-lavender-tint)) !important;
  border-left: 3px solid var(--chino-sapphire) !important;
  box-shadow: 0 2px 12px var(--chino-accent-tint) !important;
}

[class*="link_"]:hover {
  background: var(--chino-lavender-tint) !important;
}

/* Message hover glass card */
[class*="message_"][class*="cozyMessage_"] {
  border-radius: 12px !important;
  margin-left: 8px !important;
  margin-right: 8px !important;
  transition: background-color 0.14s ease !important;
}

[class*="message_"][class*="cozyMessage_"]:hover {
  background: var(--chino-msg-hover) !important;
  box-shadow: inset 2px 0 0 var(--chino-sapphire) !important;
}

/* Mentions glow */
[class*="mentioned_"] {
  background: linear-gradient(90deg, var(--chino-accent-soft), transparent) !important;
  border-radius: 12px !important;
}
[class*="mentioned_"]::before {
  background: var(--chino-sapphire) !important;
  width: 3px !important;
  border-radius: 4px !important;
  box-shadow: 0 0 10px var(--chino-border-glow) !important;
}

/* Message Composer Pill with glowing focus ring */
[class*="channelTextArea_"],
[class*="scrollableContainer_"] {
  border-radius: 18px !important;
}

[class*="channelTextArea_"] {
  background: var(--chino-glass-input) !important;
  border: 1px solid var(--chino-border) !important;
  box-shadow: 0 6px 20px var(--chino-shadow-color) !important;
  transition: border-color 0.18s ease, box-shadow 0.18s ease !important;
}

[class*="channelTextArea_"]:focus-within {
  border-color: var(--chino-sapphire) !important;
  box-shadow: 0 0 0 2px var(--chino-accent-soft), 0 8px 24px var(--chino-shadow-color) !important;
}

/* Embeds & Code Blocks */
[class*="embedFull_"] {
  background: var(--chino-embed-bg) !important;
  border-radius: 12px !important;
  border-left-width: 4px !important;
  border-top: 1px solid var(--chino-border-soft) !important;
  border-right: 1px solid var(--chino-border-soft) !important;
  border-bottom: 1px solid var(--chino-border-soft) !important;
}

pre > code,
code.inline {
  background: var(--chino-code-bg) !important;
  border: 1px solid var(--chino-border-soft) !important;
  border-radius: 8px !important;
  font-family: var(--font-code) !important;
}

/* Reactions pills */
[class*="reaction_"] {
  border-radius: 999px !important;
  background: var(--chino-reaction-bg) !important;
  border: 1px solid var(--chino-border-soft) !important;
}
[class*="reactionMe_"] {
  background: var(--chino-accent-soft) !important;
  border-color: var(--chino-sapphire) !important;
}

/* Member list full-width hover pill (never clipped to username length!) */
[class*="members_"] [class*="member_"] {
  border-radius: 11px !important;
  box-sizing: border-box !important;
  overflow: hidden !important;
  transition: background-color 0.14s ease !important;
}

[class*="members_"] [class*="member_"] [class*="memberInner_"],
[class*="members_"] [class*="member_"] [class*="layout_"],
[class*="members_"] [class*="member_"] [class*="childContainer_"] {
  width: 100% !important;
  max-width: 100% !important;
  box-sizing: border-box !important;
  border-radius: 11px !important;
}

[class*="members_"] [class*="member_"]:hover [class*="memberInner_"],
[class*="members_"] [class*="member_"]:hover > [class*="childContainer_"] {
  background: var(--chino-accent-tint) !important;
}

[class*="members_"] [class*="member_"]:hover [class*="layout_"] {
  background: transparent !important;
}

/* ================================================================
   6. Modals, Popouts, Context Menus & Settings (Crisp High Opacity)
   ================================================================ */
[class*="menu_"],
[class*="userPopoutOuter_"],
[class*="modal_"][class*="root_"],
[class*="autocomplete_"],
[class*="popoutContainer_"],
[class*="contentWrapper_"],
[class*="quickswitcher_"],
[class*="container_"][class*="scrollerBase_"][role="listbox"],
[class*="datePickerContainer_"][class*="scrollerBase_"],
[class*="popout_"][class*="scrollerBase_"][role="listbox"],
[class*="suggestions_"]:has([class*="suggestionsList_"]),
[class*="listbox_"]:has([role="option"]),
[class*="messagesPopoutWrap_"],
[class*="rolePopout_"],
[class*="attachPopout_"],
[class*="noiseCancellationPopout_"],
[class*="addGamePopout_"],
[class*="contentWarningPopout_"] {
  --background-base-lowest: var(--chino-panel-solid) !important;
  --background-base-lower: var(--chino-panel-solid) !important;
  --background-surface-high: var(--chino-panel-elevated) !important;
  --background-surface-higher: var(--chino-surface-higher) !important;
  background: var(--chino-glass-popout) !important;
  border: 1px solid var(--chino-border) !important;
  border-radius: 16px !important;
  box-shadow: 0 18px 48px var(--chino-shadow-color) !important;
}

[class*="focusLock_"] > [class*="root_"]:not([class*="user-profile"]) {
  --background-base-lowest: var(--chino-panel-solid) !important;
  --background-base-lower: var(--chino-panel-solid) !important;
  --background-surface-high: var(--chino-panel-elevated) !important;
  --background-surface-higher: var(--chino-surface-higher) !important;
  border-color: var(--chino-border) !important;
  box-shadow: 0 18px 48px var(--chino-shadow-color) !important;
}

/* Search Filters & DatePicker Popout Polish */
[class*="container_"][class*="scrollerBase_"][role="listbox"] [class*="groupHeader_"] > * {
  color: var(--chino-sapphire) !important;
  font-weight: 800 !important;
  letter-spacing: 0.2px !important;
}

[class*="container_"][class*="scrollerBase_"][role="listbox"] [class*="divider_"] {
  background-color: var(--chino-border-soft) !important;
}

[class*="container_"][class*="scrollerBase_"][role="listbox"] [class*="itemContainer_"] {
  border-radius: 10px !important;
  transition: background-color 0.12s ease !important;
}

[class*="container_"][class*="scrollerBase_"][role="listbox"] [class*="itemContainer_"]:hover,
[class*="container_"][class*="scrollerBase_"][role="listbox"] [class*="itemContainer_"][aria-selected="true"] {
  background: linear-gradient(90deg, var(--chino-accent-soft), var(--chino-lavender-tint)) !important;
}

[class*="datePickerContainer_"] [class*="calendarPicker_"] .react-datepicker,
[class*="datePickerContainer_"] [class*="calendarPicker_"] .react-datepicker__header {
  background-color: transparent !important;
  border-color: var(--chino-border-soft) !important;
}

[class*="datePickerContainer_"] [class*="calendarPicker_"] .react-datepicker {
  border: none !important;
}

[class*="standardSidebarView_"],
[class*="sidebarRegionScroller_"],
[class*="contentRegionScroller_"],
[class*="contentRegion_"] {
  background: var(--chino-settings-bg) !important;
}

/* Emoji & Command Autocomplete Selection Highlight (single crisp pill, zero double border!) */
[class*="autocomplete_"] [class*="contentTitle_"] {
  color: var(--chino-sapphire) !important;
  font-weight: 800 !important;
  letter-spacing: 0.2px !important;
}

/* Keep outer row wrappers transparent only when an inner option/base pill exists */
[class*="autocomplete_"] :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]):has(> :is([role="option"], [class*="base_"])),
[class*="autocomplete_"] [role="option"]:has([class*="base_"]) {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
}

/* Base pill geometry across all Discord autocomplete DOM variants */
[class*="autocomplete_"] :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]) [class*="base_"],
[class*="autocomplete_"] [role="option"][class*="base_"],
[class*="autocomplete_"] [role="option"]:not(:has([class*="base_"])),
[class*="autocomplete_"] :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]):not(:has([role="option"], [class*="base_"])) {
  border-radius: 10px !important;
  margin: 1px 6px !important;
  border: 1px solid transparent !important;
  box-sizing: border-box !important;
  transition: background 0.12s ease, border-color 0.12s ease, box-shadow 0.12s ease !important;
}

/* Active selection & hover pill (supports aria-selected="true", .selected_, .selectorSelected_, and :hover) */
[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  [class*="selected_"],
  [class*="selectorSelected_"]
):is(
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]) [class*="base_"],
  [role="option"][class*="base_"],
  [role="option"]:not(:has([class*="base_"])),
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]):not(:has([role="option"], [class*="base_"]))
),
[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selected_"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selectorSelected_"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]):hover,
  [role="option"]:hover
) [class*="base_"],
[class*="autocomplete_"] [role="option"]:not(:has([class*="base_"])):hover,
[class*="autocomplete_"] :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]):not(:has([role="option"], [class*="base_"])):hover {
  background: linear-gradient(90deg, var(--chino-accent-soft), var(--chino-lavender-tint)) !important;
  border: 1px solid var(--chino-border-glow) !important;
  border-left: 3px solid var(--chino-sapphire) !important;
  box-shadow: 0 2px 12px var(--chino-accent-tint) !important;
}

[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selected_"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selectorSelected_"],
  [class*="base_"][aria-selected="true"],
  [class*="base_"][class*="selected_"],
  [class*="base_"][class*="selectorSelected_"]
) [class*="autocompleteRowHeading_"] {
  color: var(--chino-sapphire) !important;
  font-weight: 800 !important;
}

[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selected_"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selectorSelected_"],
  [class*="base_"][aria-selected="true"],
  [class*="base_"][class*="selected_"],
  [class*="base_"][class*="selectorSelected_"]
) img {
  transform: scale(1.16) !important;
  transition: transform 0.12s ease !important;
}

[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  [class*="selected_"],
  [class*="selectorSelected_"]
):is(
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]) [class*="base_"],
  [role="option"][class*="base_"]
)::after,
[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selected_"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selectorSelected_"]
) [class*="base_"]::after,
[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selected_"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[class*="selectorSelected_"]
):not(:has([class*="base_"])) [class*="autocompleteRowContent_"]::after,
[class*="autocomplete_"] :is(
  [role="option"][aria-selected="true"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"])[aria-selected="true"],
  [class*="selected_"],
  [class*="selectorSelected_"]
):not(:has([class*="base_"], [class*="autocompleteRowContent_"])):is(
  [role="option"],
  :is([class*="autocompleteRow_"], [class*="autocompleteRowVertical_"], [class*="autocompleteRowHorizontal_"]):not(:has([role="option"]))
)::after {
  content: "TAB / ↵";
  margin-left: 8px;
  padding: 1px 7px;
  border-radius: 6px;
  font-family: var(--font-code);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.4px;
  color: var(--chino-badge-ink);
  background: linear-gradient(135deg, var(--chino-sky), var(--chino-lavender));
  flex-shrink: 0;
  white-space: nowrap;
}

/* ================================================================
   7. Vencord Plugins Polish (CharacterCounter, SpotifyControls, Translate, Quick Actions)
   ================================================================ */
/* Vencord CharacterCounter Pill (exact camelCase class from Vencord bundle: .vc-charCounter-counter) */
[class*="channelTextArea_"]:has(.vc-charCounter-counter) [class*="buttons_"],
[class*="scrollableContainer_"]:has(.vc-charCounter-counter) [class*="buttons_"] {
  margin-right: 78px !important;
  transition: margin-right 0.16s ease !important;
}

.vc-charCounter-counter,
[class*="vc-charCounter-counter"] {
  position: absolute !important;
  right: 12px !important;
  bottom: 17px !important;
  margin: 0 !important;
  font-family: var(--font-code) !important;
  font-size: 10.5px !important;
  font-weight: 700 !important;
  background: var(--chino-counter-bg) !important;
  border: 1px solid var(--chino-border-glow) !important;
  border-radius: 999px !important;
  padding: 2px 8px !important;
  box-shadow: 0 2px 10px var(--chino-shadow-color), inset 0 1px 0 var(--chino-inset-glint) !important;
  letter-spacing: 0.3px !important;
  line-height: 1.35 !important;
  display: inline-flex !important;
  align-items: center !important;
  gap: 1px !important;
  pointer-events: none !important;
  z-index: 3 !important;
}

.vc-charCounter-count {
  color: var(--chino-sapphire);
}

.vc-charCounter-max {
  color: var(--chino-muted) !important;
  font-weight: 600 !important;
}

.vc-charCounter-selected {
  color: var(--chino-pink) !important;
}

/* Vencord SpotifyControls docked seamlessly inside panels_ */
section[class*="panels_"] #vc-spotify-player {
  background: var(--chino-panel-solid) !important;
  border-bottom: 1px solid var(--chino-border-soft) !important;
  padding: 10px 12px !important;
  --vc-spotify-green: var(--chino-sapphire) !important;
}

section[class*="panels_"] #vc-spotify-album-image {
  border-radius: 8px !important;
  box-shadow: 0 3px 10px var(--chino-shadow-color) !important;
}

section[class*="panels_"] .vc-spotify-button {
  border-radius: 8px !important;
  transition: background-color 0.14s ease, color 0.14s ease !important;
}

section[class*="panels_"] .vc-spotify-button:hover {
  background: var(--chino-accent-tint) !important;
  color: var(--chino-sapphire) !important;
}

section[class*="panels_"] #vc-spotify-progress-bar [class*="barFill_"] {
  background: linear-gradient(90deg, var(--chino-sapphire), var(--chino-lavender)) !important;
}

section[class*="panels_"] #vc-spotify-progress-bar [class*="grabber_"] {
  background: var(--chino-sky) !important;
  border-color: var(--chino-panel-solid) !important;
}

/* Vencord Translate & MessageLinkEmbeds polish */
.vc-trans-container {
  margin-top: 6px !important;
  padding: 6px 10px !important;
  border-radius: 10px !important;
  background: var(--chino-accent-tint) !important;
  border-left: 3px solid var(--chino-lavender) !important;
}

.vc-cfc-button {
  border-radius: 8px !important;
  color: var(--chino-sapphire) !important;
}

/* Smooth subtle scrollbar thumbs */
::-webkit-scrollbar-thumb {
  border-radius: 999px !important;
  background: linear-gradient(180deg, var(--chino-accent-soft), var(--chino-lavender-tint)) !important;
}
::-webkit-scrollbar-track {
  background: transparent !important;
}
"""

LATTE_VARS_TEMPLATE = r"""
/* Catppuccin Latte (Rabbit House Day) Variable Override */
:root {
  --chino-bg-image: url("data:image/webp;base64,__LATTE_BG_B64__") !important;
  --chino-crust: #dce0e8 !important;
  --chino-panel-solid: #e6e9ef !important;
  --chino-panel-elevated: #eff1f5 !important;
  --chino-surface-higher: #dce0e8 !important;
  --chino-surface-highest: #ccd0da !important;
  --chino-text: #4c4f69 !important;
  --chino-subtext: #5c5f77 !important;
  --chino-muted: #6c6f85 !important;
  --chino-badge-ink: #eff1f5 !important;

  --chino-glass-panel: rgba(239, 241, 245, 0.78) !important;
  --chino-glass-strong: rgba(239, 241, 245, 0.88) !important;
  --chino-glass-popout: rgba(239, 241, 245, 0.96) !important;
  --chino-glass-input: rgba(230, 233, 239, 0.86) !important;
  --chino-titlebar-bg: rgba(230, 233, 239, 0.78) !important;
  --chino-settings-bg: rgba(239, 241, 245, 0.94) !important;
  --chino-embed-bg: rgba(230, 233, 239, 0.82) !important;
  --chino-code-bg: rgba(220, 224, 232, 0.88) !important;
  --chino-reaction-bg: rgba(204, 208, 218, 0.64) !important;
  --chino-msg-hover: rgba(204, 208, 218, 0.42) !important;
  --chino-counter-bg: rgba(239, 241, 245, 0.94) !important;
  --chino-backdrop-veil:
    radial-gradient(circle at 82% 28%, rgba(32, 159, 181, 0.10), transparent 46%),
    linear-gradient(125deg, rgba(239, 241, 245, 0.50) 0%, rgba(230, 233, 239, 0.36) 55%, rgba(239, 241, 245, 0.48) 100%) !important;
  --chino-inset-glint: rgba(255, 255, 255, 0.65) !important;
  --chino-shadow-color: rgba(76, 79, 105, 0.14) !important;

  --chino-border: rgba(32, 159, 181, 0.34) !important;
  --chino-border-soft: rgba(114, 135, 253, 0.22) !important;
  --chino-border-glow: rgba(32, 159, 181, 0.70) !important;
  --chino-sapphire: #209fb5 !important;
  --chino-sky: #04a5e5 !important;
  --chino-lavender: #7287fd !important;
  --chino-pink: #ea76cb !important;
  --chino-peach: #fe640b !important;
  --chino-red: #d20f39 !important;
  --chino-accent-soft: rgba(32, 159, 181, 0.20) !important;
  --chino-accent-tint: rgba(32, 159, 181, 0.12) !important;
  --chino-lavender-tint: rgba(114, 135, 253, 0.12) !important;
}

.visual-refresh,
.visual-refresh.theme-dark,
.visual-refresh .theme-dark,
.theme-dark,
.theme-light {
  __LATTE_CATPPUCCIN_VARS__
  --bg-base-primary: transparent !important;
  --bg-base-secondary: transparent !important;
  --bg-base-tertiary: transparent !important;
  --background-base-lowest: transparent !important;
  --background-base-lower: transparent !important;
  --background-base-low: var(--chino-glass-panel) !important;
  --background-surface-high: var(--chino-glass-strong) !important;
  --background-surface-higher: var(--chino-reaction-bg) !important;
  --background-surface-highest: var(--chino-reaction-bg) !important;
  --background-floating: var(--chino-glass-popout) !important;
  --modal-background: var(--chino-glass-popout) !important;
  --modal-footer-background: var(--chino-panel-solid) !important;
  --background-primary: transparent !important;
  --background-secondary: transparent !important;
  --background-secondary-alt: transparent !important;
  --background-tertiary: transparent !important;
  --channeltextarea-background: var(--chino-glass-input) !important;
  --chat-background-default: transparent !important;
  --home-background: transparent !important;
}

/* Override dark-mode-only Catppuccin hardcoded white/crust contrast selectors */
.visual-refresh.theme-dark [class*="text_"],
.visual-refresh.theme-dark [class*="name_"],
.visual-refresh.theme-dark [class*="username_"],
.visual-refresh.theme-dark [class*="messageContent_"],
.visual-refresh.theme-dark [class*="channelName_"] {
  color: var(--text-default);
}

.visual-refresh.theme-dark section[class*="panels_"] {
  --text-default: #4c4f69 !important;
  --text-strong: #4c4f69 !important;
  --text-muted: #6c6f85 !important;
  --interactive-icon-default: #4c4f69 !important;
  --interactive-text-default: #4c4f69 !important;
  --background-mod-subtle: rgba(88, 91, 112, 0.14) !important;
  --background-mod-normal: rgba(88, 91, 112, 0.18) !important;
  --background-mod-strong: rgba(88, 91, 112, 0.30) !important;
}

.visual-refresh.theme-dark button[class*="button_"][class*="lookFilled_"][class*="colorBrand_"],
.visual-refresh.theme-dark button[class^="button_"][class*=" primary_"] {
  color: #eff1f5 !important;
}
"""

BLUR_OVERLAY_CSS = r"""
/* KDE Better Blur DX translucent window backdrop (requires transparent: true in Vesktop settings.json) */
body,
#app-mount {
  background: transparent !important;
}

:root {
  --chino-bg-opacity: 0.48 !important;
}
"""


def encode_webp(src: Path, resize: str, quality: int, extra_args: list[str] | None = None) -> str:
    with tempfile.NamedTemporaryFile(suffix=".webp", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        cmd = ["magick", str(src), "-resize", resize]
        if extra_args:
            cmd.extend(extra_args)
        cmd.extend(["-quality", str(quality), str(tmp)])
        subprocess.run(cmd, check=True)
        raw = tmp.read_bytes()
        print(f"Encoded {src.name} -> {resize} webp: {len(raw)/1024:.1f} KiB")
        return base64.b64encode(raw).decode("ascii")
    finally:
        tmp.unlink(missing_ok=True)


def extract_catppuccin_latte_vars() -> str:
    """Reuse the official Catppuccin Latte Sapphire variable block from catppuccin-mocha-sapphire.theme.css."""
    if not CATPPUCCIN_CSS.is_file():
        return (
            "--text-default: #4c4f69 !important;\n"
            "  --text-strong: #4c4f69 !important;\n"
            "  --text-muted: #6c6f85 !important;\n"
            "  --text-subtle: #5c5f77 !important;\n"
            "  --interactive-icon-default: #4c4f69 !important;\n"
            "  --interactive-text-default: #4c4f69 !important;\n"
            "  --brand-500: #209fb5 !important;\n"
        )
    raw = CATPPUCCIN_CSS.read_text(encoding="utf-8")
    for m in re.finditer(r"\.visual-refresh\.theme-light[^{]*\{([^}]+)\}", raw):
        blk = m.group(1)
        if len(blk) > 2000 and "--text-default" in blk:
            out_lines = []
            for item in blk.split(";"):
                item = item.strip()
                if not item or ":" not in item:
                    continue
                k, v = item.split(":", 1)
                k = k.strip()
                v = v.strip()
                if k in (
                    "--bg-base-primary", "--bg-base-secondary", "--bg-base-tertiary",
                    "--background-base-lowest", "--background-base-lower", "--background-base-low",
                    "--background-surface-high", "--background-surface-higher", "--background-surface-highest",
                    "--background-primary", "--background-secondary", "--background-secondary-alt",
                    "--background-tertiary", "--chat-background-default", "--home-background",
                    "--modal-background", "--modal-footer-background",
                ):
                    continue
                if "!important" not in v:
                    v = f"{v} !important"
                out_lines.append(f"  {k}: {v};")
            return "\n".join(out_lines)
    return ""


def configure_plugins() -> None:
    if not SETTINGS_FILE.exists():
        return
    data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    existing_themes = data.get("enabledThemes", [])
    if any("chino-rabbit-house" in t for t in existing_themes):
        themes = existing_themes
    else:
        themes = []
        if CATPPUCCIN_CSS.exists():
            themes.append("catppuccin-mocha-sapphire.theme.css")
        themes.append("chino-rabbit-house.theme.css")
    data["enabledThemes"] = themes
    data["useQuickCss"] = True
    # Allow Chromium/Electron background throttling to cut idle RAM & CPU
    data["disableBackgroundOptimization"] = False

    plugins = data.get("plugins", {})
    enable_list = (
        # Core / APIs
        "ChatInputButtonAPI",
        "MemberListDecoratorsAPI",
        "MessageAccessoriesAPI",
        "MessageDecorationsAPI",
        "MessagePopoverAPI",
        "MessageUpdaterAPI",
        "ServerListAPI",
        "UserSettingsAPI",
        "DynamicImageModalAPI",
        # Existing navigation & QoL
        "PinDMs",
        "KeepCurrentChannel",
        "WebKeybinds",
        "BetterFolders",
        "CallTimer",
        "CharacterCounter",
        "ReadAllNotificationsButton",
        # Dev & productivity
        "FixCodeblockGap",
        "Unindent",
        "CopyFileContents",
        "SendTimestamps",
        "ClearURLs",
        "Translate",
        "QuickReply",
        "ReplyTimestamp",
        "PreviewMessage",
        "MessageLinkEmbeds",
        # Media & voice (Wayland)
        "BiggerStreamPreview",
        "PictureInPicture",
        "VolumeBooster",
        "VoiceChatDoubleClick",
        "FixImagesQuality",
        "ImageLink",
        "SpotifyControls",
        # UI & profile details
        "BetterGifPicker",
        "GifPaste",
        "MoreQuickReactions",
        "PlatformIndicators",
        "PermissionsViewer",
        "ShowConnections",
        "ServerInfo",
    )
    for p in enable_list:
        entry = plugins.setdefault(p, {})
        entry["enabled"] = True

    # Sensible defaults for Indonesian/English translation & booster
    tr = plugins.setdefault("Translate", {"enabled": True})
    tr.setdefault("receivedInput", "auto")
    tr.setdefault("receivedOutput", "id")
    tr.setdefault("sentInput", "auto")
    tr.setdefault("sentOutput", "en")
    tr.setdefault("autoTranslate", False)

    vb = plugins.setdefault("VolumeBooster", {"enabled": True})
    vb.setdefault("multiplier", 2)

    # Keep Vencord WebRichPresence off because Vesktop bundles native arRPC
    if "WebRichPresence (arRPC)" in plugins:
        plugins["WebRichPresence (arRPC)"]["enabled"] = False
    # Avoid continuous GIF/avatar animation & eager settings preloading
    plugins.setdefault("AlwaysAnimate", {})["enabled"] = False
    if "BetterSettings" in plugins and isinstance(plugins["BetterSettings"], dict):
        plugins["BetterSettings"]["eagerLoad"] = False

    data["plugins"] = plugins
    SETTINGS_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")

    # Ensure Vesktop's own arRPC server is enabled in ~/.config/vesktop/settings.json
    VESKTOP_APP_SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    app_cfg = {}
    if VESKTOP_APP_SETTINGS.is_file():
        try:
            app_cfg = json.loads(VESKTOP_APP_SETTINGS.read_text(encoding="utf-8"))
        except Exception:
            app_cfg = {}
    if not isinstance(app_cfg, dict):
        app_cfg = {}
    if app_cfg.get("arRPC") is not True:
        app_cfg["arRPC"] = True
        VESKTOP_APP_SETTINGS.write_text(json.dumps(app_cfg, indent=4) + "\n", encoding="utf-8")

    print(f"enabledThemes: {data['enabledThemes']}")
    print(f"Enabled curated plugins: {len(enable_list)} plugins configured")


def main():
    THEME_DIR.mkdir(parents=True, exist_ok=True)

    bg_mocha_b64 = encode_webp(
        WP_MOCHA_SRC,
        "1600x1000^",
        80,
        ["-gaussian-blur", "0x3.5", "-modulate", "76,112,100"],
    )
    latte_src = WP_LATTE_SRC if WP_LATTE_SRC.is_file() else WP_MOCHA_SRC
    bg_latte_b64 = encode_webp(
        latte_src,
        "1600x1000^",
        80,
        ["-gaussian-blur", "0x3.5", "-modulate", "106,96,100"],
    )
    av_b64 = encode_webp(AVATAR_SRC, "128x128^", 86)

    mocha_css = CSS_TEMPLATE.replace("__BG_B64__", bg_mocha_b64).replace("__AVATAR_B64__", av_b64)
    OUT_MOCHA_CSS.write_text(mocha_css, encoding="utf-8")
    print(f"Wrote {OUT_MOCHA_CSS} ({len(mocha_css)/1024:.1f} KiB)")

    latte_vars_block = (
        LATTE_VARS_TEMPLATE
        .replace("__LATTE_BG_B64__", bg_latte_b64)
        .replace("__LATTE_CATPPUCCIN_VARS__", extract_catppuccin_latte_vars())
    )
    OUT_LATTE_LIVE.write_text(latte_vars_block.strip() + "\n", encoding="utf-8")
    print(f"Wrote {OUT_LATTE_LIVE} ({len(latte_vars_block)/1024:.1f} KiB)")

    latte_theme = (
        mocha_css
        .replace("@name Chino Rabbit House\n", "@name Chino Rabbit House (Latte)\n")
        + "\n"
        + latte_vars_block
    )
    OUT_LATTE_CSS.write_text(latte_theme, encoding="utf-8")
    print(f"Wrote {OUT_LATTE_CSS} ({len(latte_theme)/1024:.1f} KiB)")

    OUT_BLUR_LIVE.write_text(BLUR_OVERLAY_CSS.strip() + "\n", encoding="utf-8")
    print(f"Wrote {OUT_BLUR_LIVE}")

    configure_plugins()

    # If desktop is currently in Latte mode, refresh quickCss live overlay immediately
    if STATE_FILE.is_file() and STATE_FILE.read_text(encoding="utf-8").strip().lower() == "latte":
        chino_theme = Path.home() / ".local/bin/chino-theme"
        if chino_theme.is_file():
            subprocess.run(["python3", str(chino_theme), "latte"], check=False)


if __name__ == "__main__":
    main()
