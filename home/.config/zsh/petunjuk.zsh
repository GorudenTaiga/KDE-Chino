# Petunjuk di terminal: daftar aplikasi untuk `flatpak install`, parameter tanpa harus mengetik "-",
# dan papan saran saat prompt kosong.
# Dimuat oleh .zshrc sesudah carapace dan zsh-autocomplete. Matikan papannya dengan CHINO_PETUNJUK=0.

# --- flatpak install -------------------------------------------------------
# Carapace butuh sekitar 1,5 detik dan hanya mencocokkan awal ID ("fire" tidak menemukan
# org.mozilla.firefox). Di sini daftarnya disimpan sehari dan dicari di nama, ID, lalu keterangan.
_chino_flatpak_refresh='t=$(mktemp "$1.XXXXXX") || exit
flatpak remote-ls --app --columns=application,name,description >"$t" 2>/dev/null && [ -s "$t" ] && mv "$t" "$1" || rm -f "$t"'

_chino_flatpak_find() {  # $1 = kata yang dicari; hasil di $reply sebagai "ID<tab>keterangan"
    emulate -L zsh -o extended_glob
    local cache=$HOME/.cache/zsh/flatpak-apps.tsv line id
    local -a lines found stale
    local -A seen
    if [[ ! -s $cache ]]; then
        mkdir -p $cache:h
        sh -c ${_chino_flatpak_refresh/--app/--app --cached} sh $cache
    else
        stale=( $cache(Nmd+0) )
        if (( $#stale )); then
            touch $cache  # terminal lain tidak ikut mengunduh
            setsid -f sh -c $_chino_flatpak_refresh sh $cache &>/dev/null
        fi
    fi
    reply=()
    [[ -s $cache ]] || return 1
    lines=( "${(@f)$(<$cache)}" )
    # Kolom: ID, nama, keterangan. (b) membuat *, [, dan sejenisnya dicari apa adanya.
    found=( ${(M)lines:#(#i)*${(b)1}*} )
    local -a by_name=()
    for line in $found; do
        [[ ${line%$'\t'*} == (#i)*${(b)1}* ]] && by_name+=( $line )
    done
    (( $#by_name )) && found=( $by_name )
    for line in $found; do
        id=${line%%$'\t'*}
        (( $+seen[$id] )) && continue
        seen[$id]=1
        reply+=( "$id"$'\t'"${line##*$'\t'}" )
    done
}

_chino_flatpak() {
    if [[ ${words[2]-} != install || $PREFIX == -* ]] || (( CURRENT < 3 )); then
        _carapace_completer "$@"
        return
    fi
    local -a reply ids shown
    local line id
    integer width=0
    _chino_flatpak_find "$PREFIX$SUFFIX"
    if (( ! $#reply )); then
        _message "Tidak ada aplikasi Flatpak bernama \"${PREFIX//\%/%%}\""
        return 1
    fi
    [[ -z $PREFIX ]] && _message -e apps 'Ketik nama aplikasinya, misalnya: firefox'
    reply=( $reply[1,200] )
    for line in $reply; do
        id=${line%%$'\t'*}
        ids+=( $id )
        (( $#id > width )) && width=$#id
    done
    (( width > 44 )) && width=44
    for line in $reply; do
        id=${line%%$'\t'*}
        line="${(r:width:)id}  ❯ ${line#*$'\t'}"
        shown+=( ${line[1,COLUMNS-2]} )
    done
    compadd -U -V aplikasi -l -d shown -a ids
}

# --- parameter tanpa mengetik "-" -------------------------------------------
# Carapace hanya memberi parameter setelah "-" diketik, jadi `python3 ` tampak hanya menerima file.
typeset -gA _chino_flags_first=(
    python  '-m -c -i -V'
    python3 '-m -c -i -V'
    node    '--watch -e --env-file --inspect -v'
    php     '-S -r -l -i -m -v'
)

_chino_flags() {  # $@ = kata-kata sebelum kursor; hasil di $reply: "nilai<tab>tampilan<tab>keterangan"
    emulate -L zsh
    local cmd=${1:t}
    reply=()
    (( $+commands[jq] )) || return 1
    reply=( ${(f)"$(carapace $cmd export $cmd "${@:2}" - 2>/dev/null | jq -r --arg first "${_chino_flags_first[$cmd]-}" '
        ($first | split(" ")) as $first
        | [.values[]? | select(.value | startswith("-")) | {v: .value, d: ((.description // "") | gsub("\\s+"; " "))}]
        | to_entries
        # -a dan --all dengan keterangan yang sama menjadi satu baris
        | group_by(if .value.d == "" then .value.v else .value.d end) | map(
            if length == 2 and ([.[].value.v | startswith("--")] | sort) == [false, true]
            then sort_by(.value.v | startswith("--")) | [{key: (map(.key) | min), value: {v: .[0].value.v, s: (map(.value.v) | join(", ")), d: .[0].value.d}}]
            else map(.value.s = .value.v) end) | add // []
        | sort_by(.value.v as $v | ($first | index($v)) // 99, .key)
        | .[].value | "\(.v)\t\(.s)\t\(.d)"' 2>/dev/null)"} )
}

_chino_flags_add() {  # memakai $reply dari _chino_flags
    local -a values shown
    local line name
    integer width=0
    for line in $reply; do
        name=${${line#*$'\t'}%%$'\t'*}
        (( $#name > width )) && width=$#name
    done
    (( width > 28 )) && width=28
    for line in $reply; do
        values+=( ${line%%$'\t'*} )
        name=${${line#*$'\t'}%%$'\t'*}
        line="${(r:width:)name}  ❯ ${line##*$'\t'}"
        shown+=( ${line[1,COLUMNS-2]} )
    done
    compadd -V parameter -X '%F{#74c7ec}── parameter (ketik - untuk semuanya) ──%f' -l -d shown -a -- values
}

if (( $+functions[_carapace_completer] && ! $+functions[_chino_carapace] )); then
    functions -c _carapace_completer _chino_carapace
    _carapace_completer() {
        local -a reply
        [[ -z $PREFIX$SUFFIX ]] && (( CURRENT > 1 )) && _chino_flags "${(@Q)words[1,CURRENT-1]}"
        if (( ! $#reply )); then
            _chino_carapace "$@"
            return
        fi
        # zsh-autocomplete membagi satu batas baris untuk semua pilihan. Sisihkan sebagian supaya
        # parameter tetap terlihat di folder yang ramai; tanpa daftar sering dipakai cukup judulnya.
        integer reserve=0 code
        local partial=
        if (( ${_autocomplete__max_lines:-0} > 10 )); then
            reserve=$(( $+_chino_flags_first[${${(Q)words[1]}:t}] ? 6 : 2 ))
            (( _autocomplete__max_lines -= reserve ))
        fi
        _chino_carapace "$@"
        code=$?
        if (( reserve )); then
            (( _autocomplete__max_lines += reserve ))
            partial=${_autocomplete__partial_list-}
            unset _autocomplete__partial_list
        fi
        _chino_flags_add && code=0
        [[ -n $partial ]] && typeset -g _autocomplete__partial_list=$partial
        return code
    }
fi

# --- papan saat prompt kosong ----------------------------------------------
_chino_hint_tips=(
    'Ctrl+R: cari perintah lama'
    'clue <perintah>: penjelasan singkat'
    'z <folder>: lompat ke folder yang pernah dibuka'
    'lg: tampilan Git (lazygit)'
    'chino doctor: periksa kesehatan laptop'
)

_chino_hint_lines() {  # hasil di $reply: baris perintah yang sering, lalu satu saran
    emulate -L zsh -o extended_glob
    local db=$HOME/.atuin/data/history.db rows= label= tip= pm=npm
    reply=()
    if [[ -r $db ]] && (( $+commands[sqlite3] )); then
        # Hanya perintah pendek yang berhasil, tanpa apa pun yang mirip kunci rahasia.
        local pick="select command from history where deleted_at is null and exit = 0 and length(command) between 2 and 32
            and instr(command, char(10)) = 0 and command not like 'cd %' and command not in ('cd', 'ls', 'll', 'c', 'clear', 'exit')
            and not (command like '%key%' or command like '%token%' or command like '%pass%' or command like '%secret%')"
        local rank="group by trim(command) order by count(*) desc, max(timestamp) desc limit 3"
        label='Sering di folder ini'
        rows=$(sqlite3 -readonly -cmd '.timeout 200' $db "$pick and cwd = '${PWD//\'/''}' $rank" 2>/dev/null)
        if [[ -z $rows ]]; then
            label='Sering dipakai'
            rows=$(sqlite3 -readonly -cmd '.timeout 200' $db "$pick $rank" 2>/dev/null)
        fi
        [[ -n $rows ]] && reply+=( "$label  ${(j: · :)${(f)rows}}" )
    fi
    if [[ -f package.json ]] && [[ $(<package.json) == *'"dev"'[[:space:]]#:* ]]; then
        [[ -f pnpm-lock.yaml ]] && pm=pnpm
        [[ -f yarn.lock ]] && pm=yarn
        [[ -f bun.lock || -f bun.lockb ]] && pm=bun
        tip="$pm run dev"
    elif [[ -f artisan ]]; then tip='php artisan serve'
    elif [[ -f go.mod ]]; then tip='go run .'
    elif [[ -f justfile ]]; then tip='just --list'
    elif [[ -f compose.yaml || -f compose.yml || -f docker-compose.yml || -f docker-compose.yaml ]]; then tip='docker compose up -d'
    fi
    if [[ -n $tip ]]; then
        reply+=( "Bisa dicoba  $tip" )
    else
        reply+=( "Tahukah kamu  ${_chino_hint_tips[RANDOM % $#_chino_hint_tips + 1]}" )
    fi
}

# Ditampilkan dengan `zle -M`, bukan widget completion: compadd dari line-init merusak memori zsh 5.9.3
# begitu menu riwayat dibuka (free(): corrupted unsorted chunks).
_chino_hint_show() {
    emulate -L zsh
    [[ $CONTEXT == start && -z $BUFFER && ${CHINO_PETUNJUK:-1} != 0 ]] || return 0
    (( KEYS_QUEUED_COUNT || PENDING )) && return 0
    local -a reply lines
    local line
    _chino_hint_lines
    for line in $reply; do
        line="  ${(r:20:)${line%%  *}}  ${line#*  }"
        lines+=( ${line[1,COLUMNS-2]} )
    done
    zle -M ${(F)lines}
    return 0
}

# --- perintah titipan chino-proyek ------------------------------------------
# CHINO_JALANKAN langsung dijalankan di prompt pertama, CHINO_SIAPKAN hanya ditulis dan menunggu Enter.
if [[ -n ${CHINO_JALANKAN-}${CHINO_SIAPKAN-} ]]; then
    typeset -g _chino_titip=${CHINO_JALANKAN:-$CHINO_SIAPKAN}
    typeset -gi _chino_titip_jalan=$(( ${#CHINO_JALANKAN} > 0 ))
    unset CHINO_JALANKAN CHINO_SIAPKAN
    _chino_titip_tulis() {
        [[ $CONTEXT == start && -n $_chino_titip ]] || return 0
        BUFFER=$_chino_titip
        CURSOR=$#BUFFER
        _chino_titip=
        (( _chino_titip_jalan )) && zle .accept-line
        return 0
    }
fi

if [[ -o interactive ]]; then
    if (( $+functions[_chino_titip_tulis] )); then
        autoload -Uz add-zle-hook-widget
        add-zle-hook-widget line-init _chino_titip_tulis
    fi
    if (( $+functions[.autocomplete:async:complete:callback] )); then
        # zsh-autocomplete membersihkan area di bawah prompt sesaat setelah prompt muncul,
        # jadi papan ditulis sesudah langkah itu selesai.
        functions -c .autocomplete:async:complete:callback _chino_autocomplete_callback
        .autocomplete:async:complete:callback() {
            _chino_autocomplete_callback "$@"
            local -i code=$?
            _chino_hint_show
            return code
        }
    else
        autoload -Uz add-zle-hook-widget
        add-zle-hook-widget line-init _chino_hint_show
    fi
    (( $+functions[compdef] && $+functions[_carapace_completer] )) && compdef _chino_flatpak flatpak
fi
