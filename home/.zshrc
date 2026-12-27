# ==========================================================
# Zsh Config — Arch Linux KDE Plasma 6 (Catppuccin Mocha)
# Dilengkapi Terminal IntelliSense: zsh-autocomplete + carapace
# ==========================================================

# PATH additions (uv tools, goose CLI, carapace, bun, local binaries)
export PATH="$HOME/.local/bin:$HOME/.bun/bin:$PATH"
export EDITOR="nvim"
export VISUAL="code"

# API key AI hanya diberikan ke alat AI, tidak diekspor ke semua program
_with_ai_env() {
    (
        if [ -f "$HOME/.config/ai-agents/providers.env" ]; then
            set -a
            source "$HOME/.config/ai-agents/providers.env"
            set +a
        fi
        command "$@"
    )
}
aider() { _with_ai_env aider "$@" }
goose() { _with_ai_env goose "$@" }
opencode() { _with_ai_env opencode "$@" }

# History
HISTFILE="$HOME/.zsh_history"
HISTSIZE=10000
SAVEHIST=10000
setopt HIST_IGNORE_DUPS HIST_IGNORE_ALL_DUPS HIST_IGNORE_SPACE HIST_SAVE_NO_DUPS SHARE_HISTORY APPEND_HISTORY

# Keybindings dasar (HARUS sebelum zsh-autocomplete agar panah atas/bawah tidak tertimpa!)
bindkey -e
bindkey '^[[H' beginning-of-line
bindkey '^[[F' end-of-line
bindkey '^[[3~' delete-char

# ----------------------------------------------------------
# Real-time IntelliSense / Tooltip Helper (load BEFORE compdef)
# ----------------------------------------------------------
# Custom command descriptions & completion overrides
[ -d "$HOME/.config/zsh/completions" ] && fpath=("$HOME/.config/zsh/completions" $fpath)
[ -r "$HOME/.cache/zsh/cmd-descriptions.zsh" ] && source "$HOME/.cache/zsh/cmd-descriptions.zsh"

# Note: jangan panggil `compinit` manual saat memakai zsh-autocomplete.
if [ -r "$HOME/.local/share/zsh/plugins/zsh-autocomplete/zsh-autocomplete.plugin.zsh" ]; then
    zstyle ':autocomplete:*' min-input 1
    zstyle ':autocomplete:*' delay 0.08
    # Bawaannya 1 detik; daftar yang lebih lambat dari itu hilang tanpa pesan. Harus bilangan bulat.
    zstyle ':autocomplete:*' timeout 3
    zstyle ':autocomplete:*' add-semicolon no
    zstyle ':autocomplete:*' list-lines 14
    zstyle ':autocomplete:*' recent-dirs zoxide
    zstyle ':autocomplete:history-search-backward:*' list-lines 8
    source "$HOME/.local/share/zsh/plugins/zsh-autocomplete/zsh-autocomplete.plugin.zsh"
    # Buat Tab memasukkan/memilih suggestion pertama, Shift+Tab mundur
    bindkey '\t' menu-complete
    [ -n "${terminfo[kcbt]:-}" ] && bindkey "$terminfo[kcbt]" reverse-menu-complete
    # Di dalam menu dropdown, Enter langsung pakai pilihan (tidak menunggu Enter kedua)
    bindkey -M menuselect '\r' .accept-line
    bindkey -M menuselect '^[[B' down-line-or-history
    bindkey -M menuselect '^[[A' up-line-or-history
    # Panah kiri/kanan menggeser kursor di perintah, bukan pindah ke pilihan sebelah
    bindkey -M menuselect '^[[D' .backward-char '^[OD' .backward-char
    bindkey -M menuselect '^[[C' .forward-char '^[OC' .forward-char
else
    autoload -Uz compinit
    compinit -d "$HOME/.zcompdump"
fi

# Styling tooltip/dropdown completion (Catppuccin Mocha Sapphire + Deskripsi Command)
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Za-z}'
zstyle ':completion:*' verbose yes
zstyle ':completion:*:commands' extra-verbose yes
zstyle ':completion:*' list-separator '❯'
zstyle ':completion:*:descriptions' format '%F{#74c7ec}── %d ──%f'
zstyle ':completion:*:messages' format '%F{#b4befe}%d%f'
zstyle ':completion:*:warnings' format '%F{#f38ba8}Tidak ada kecocokan: %d%f'
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}" '=(#b)(* )(❯)( *)=0=38;2;116;199;236=38;2;166;173;200' 'ma=48;2;49;50;68;38;2;116;199;236;1'
zstyle ':completion:*' group-name ''

# Carapace — rich flag & subcommand tooltips untuk 600+ CLI (git, docker, pnpm, yay, ollama, dll.)
if command -v carapace >/dev/null 2>&1; then
    export CARAPACE_BRIDGES='zsh,fish,bash,inshellisense'
    source <(carapace _carapace zsh)
fi

# Autosuggestions (ghost text abu-abu di depan kursor)
if [ -r /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh ]; then
    ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=#6c7086'
    ZSH_AUTOSUGGEST_STRATEGY=(history completion)
    source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
fi

# Modern CLI tool integrations
[ -r "$HOME/.cache/chino/shell-theme.zsh" ] && source "$HOME/.cache/chino/shell-theme.zsh"
command -v fzf >/dev/null 2>&1 && source <(fzf --zsh)
command -v zoxide >/dev/null 2>&1 && eval "$(zoxide init zsh)"
if command -v mise >/dev/null 2>&1; then
    eval "$(mise activate zsh)"
elif command -v fnm >/dev/null 2>&1; then
    eval "$(fnm env --use-on-cd --shell zsh)"
fi
command -v direnv >/dev/null 2>&1 && eval "$(direnv hook zsh)"
command -v atuin >/dev/null 2>&1 && eval "$(atuin init zsh --disable-up-arrow)"
command -v starship >/dev/null 2>&1 && eval "$(starship init zsh)"

# Pastikan Tab & panah bawah masuk ke menu tooltip zsh-autocomplete
# (diletakkan SETELAH fzf --zsh agar ^I tidak tertimpa fzf-completion!)
if (( $+widgets[down-line-or-select] )); then
    bindkey '\t' menu-select
    [ -n "${terminfo[kcbt]:-}" ] && bindkey "$terminfo[kcbt]" reverse-menu-complete
    bindkey '^[[B' down-line-or-select
    bindkey '^[OB' down-line-or-select
    bindkey -M menuselect '\t' menu-complete
    [ -n "${terminfo[kcbt]:-}" ] && bindkey -M menuselect "$terminfo[kcbt]" reverse-menu-complete
    bindkey -M menuselect '^[[B' down-line-or-history
    bindkey -M menuselect '^[OB' down-line-or-history
    bindkey -M menuselect '^[[A' up-line-or-history
    bindkey -M menuselect '^[OA' up-line-or-history
    bindkey -M menuselect '\r' .accept-line
fi

# Daftar aplikasi untuk `flatpak install` dan papan saran saat prompt kosong
[ -r "$HOME/.config/zsh/petunjuk.zsh" ] && source "$HOME/.config/zsh/petunjuk.zsh"

# Aliases
if command -v eza >/dev/null 2>&1; then
    alias ls='eza --icons=auto --group-directories-first'
    alias ll='eza -la --icons=auto --group-directories-first'
    alias la='eza -a --icons=auto --group-directories-first'
    alias lt='eza --tree --level=2 --icons=auto'
fi
command -v bat >/dev/null 2>&1 && alias cat='bat --paging=never'
command -v glow >/dev/null 2>&1 && alias md='glow -p'
if command -v kitten >/dev/null 2>&1; then
    alias icat='kitten icat'
    alias img='kitten icat --align=left'
fi
alias lg='lazygit'
alias lzd='lazydocker'
alias nv='nvim'
command -v atac >/dev/null 2>&1 && alias api='atac'
command -v scooter >/dev/null 2>&1 && alias sr='scooter'
command -v rainfrog >/dev/null 2>&1 && alias db='devenv ui'

# Yazi wrapper: otomatis cd ke folder terakhir saat keluar dari Yazi
y() {
    local tmp="$(mktemp -t "yazi-cwd.XXXXXX")" cwd
    yazi "$@" --cwd-file="$tmp"
    IFS= read -r -d '' cwd < "$tmp"
    [ -n "$cwd" ] && [ "$cwd" != "$PWD" ] && builtin cd -- "$cwd"
    rm -f -- "$tmp"
}

# Zellij Sessionizer cepat untuk proyek (~/Projects & Umum)
zjs() {
    local pick dir name layout="dev"
    if command -v tv >/dev/null 2>&1; then
        pick="$(chino-proyek list 2>/dev/null | tv 2>/dev/null)" || return 0
    elif command -v fzf >/dev/null 2>&1; then
        pick="$(chino-proyek list 2>/dev/null | fzf --prompt='Proyek ❯ ')" || return 0
    else
        echo "Pasang television (tv) atau fzf untuk zjs." >&2; return 1
    fi
    [ -n "$pick" ] || return 0
    if [[ "$pick" == Umum/* ]]; then
        dir="/run/media/$USER/Umum/Projects/${pick#Umum/}"
        [ -d "$dir" ] || chino-proyek umum >/dev/null 2>&1
    else
        dir="$HOME/Projects/$pick"
    fi
    [ -d "$dir" ] || { echo "Folder tidak ditemukan: $dir" >&2; return 1; }
    name="${${pick:t}//[^a-zA-Z0-9_-]/-}"
    if [ -f "$dir/artisan" ]; then layout="laravel"
    elif [ -f "$dir/package.json" ]; then layout="web"
    fi
    (cd "$dir" && zellij attach -c "$name" options --default-layout "$layout")
}
command -v xh >/dev/null 2>&1 && alias http='xh' && alias https='xh --https'
command -v dust >/dev/null 2>&1 && alias du='dust'
command -v just >/dev/null 2>&1 && alias j='just'
if [[ "$TERM" == "xterm-kitty" || -n "${KITTY_WINDOW_ID:-}" ]]; then
    alias ff='fastfetch --logo-type kitty-direct --logo ~/.config/fastfetch/chino-logo.png --logo-width 28 --logo-preserve-aspect-ratio'
    alias ff-mosaic='fastfetch --logo-type kitty-direct --logo ~/.config/fastfetch/chino-text-mosaic.png --logo-width 28 --logo-preserve-aspect-ratio'
    alias ff-pure='fastfetch --logo-type kitty-direct --logo ~/.config/fastfetch/chino-text-pure.png --logo-width 28 --logo-preserve-aspect-ratio'
    alias ff-cutout='fastfetch --logo-type kitty-direct --logo ~/.config/fastfetch/chino-cutout.png --logo-width 28 --logo-preserve-aspect-ratio'
else
    alias ff='fastfetch'
fi
alias ff-text='fastfetch --file-raw ~/.config/fastfetch/chino-ansi.txt'
ff-style() {
    local target="$HOME/.config/fastfetch/chino-${1:-text-mosaic}.png"
    [ "$1" = "mosaic" ] && target="$HOME/.config/fastfetch/chino-text-mosaic.png"
    [ "$1" = "pure" ] && target="$HOME/.config/fastfetch/chino-text-pure.png"
    [ "$1" = "cutout" ] && target="$HOME/.config/fastfetch/chino-cutout.png"
    if [ -f "$target" ]; then
        cp "$target" "$HOME/.config/fastfetch/chino-logo.png" && ff
    else
        echo "Gunakan: ff-style [mosaic|pure|cutout]"
    fi
}
alias c='clear'
alias ..='cd ..'
alias ...='cd ../..'
alias grep='grep --color=auto'

clue() {
    if [ -z "${1:-}" ]; then
        echo "Penggunaan: clue <nama-perintah>  (contoh: clue devenv, clue lg, clue rg)"
        return 1
    fi
    local cmd="$1"
    local desc="${_command_descriptions[$cmd]:-}"
    echo -e "\033[1;38;2;116;199;236m$cmd\033[0m — ${desc:-Belum ada deskripsi kustom (cek tipe & bantuan singkat di bawah)}"
    type "$cmd" 2>/dev/null || true
}

clues-refresh() {
    if [ -x "$HOME/.local/bin/build-zsh-cmd-clues.py" ]; then
        python3 "$HOME/.local/bin/build-zsh-cmd-clues.py" && source "$HOME/.cache/zsh/cmd-descriptions.zsh"
    fi
}

# Syntax Highlighting (HARUS paling terakhir!)
[ -r /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh ] && source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh

# Greeting (gambar Kafuu Chino di Kitty, fallback ASCII kecil di terminal lain)
if [[ -o interactive ]] && [[ -z "$FASTFETCH_SHOWN" ]] && command -v fastfetch >/dev/null 2>&1; then
    export FASTFETCH_SHOWN=1
    if [[ "$TERM" == "xterm-kitty" || -n "${KITTY_WINDOW_ID:-}" ]]; then
        fastfetch --logo-type kitty-direct --logo ~/.config/fastfetch/chino-logo.png --logo-width 28 --logo-preserve-aspect-ratio
    else
        fastfetch
    fi
fi
