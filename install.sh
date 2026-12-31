#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# kez-dots interactive & one-line remote installer
# Supports:
#   bash <(curl -fsSL https://raw.githubusercontent.com/str1kez-ex/kez-dots/main/install.sh)
#   curl -fsSL https://raw.githubusercontent.com/str1kez-ex/kez-dots/main/install.sh | bash
#   ./install.sh [options]
# ==============================================================================

REPO_URL="${KEZ_DOTS_REPO:-https://github.com/str1kez-ex/kez-dots.git}"
REPO_BRANCH="${KEZ_DOTS_BRANCH:-main}"
DEFAULT_CLONE_DIR="${KEZ_DOTS_DIR:-${HOME}/kez-dots}"

if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
    printf '\033[31m[✗]\033[0m Не запускай установщик от root (sudo). Запусти от обычного пользователя.\n' >&2
    exit 1
fi

RAW_SOURCE="${BASH_SOURCE[0]:-}"
SCRIPT_DIR=""
if [[ -n "$RAW_SOURCE" && -e "$RAW_SOURCE" ]]; then
    SCRIPT_DIR="$(cd -- "$(dirname -- "$RAW_SOURCE")" && pwd)"
fi

# Remote bootstrap when executed via curl/stdin or outside a cloned kez-dots directory
if [[ -z "$SCRIPT_DIR" || ! -f "${SCRIPT_DIR}/core/hypr/hyprland.lua" || ! -f "${SCRIPT_DIR}/packages.txt" ]]; then
    printf '\033[36m[i]\033[0m Загрузка репозитория kez-dots (%s)...\n' "$REPO_URL"
    if ! command -v git >/dev/null 2>&1; then
        if command -v pacman >/dev/null 2>&1; then
            sudo pacman -S --needed --noconfirm git
        else
            printf '\033[31m[✗]\033[0m Требуется git для загрузки репозитория.\n' >&2
            exit 1
        fi
    fi

    if [[ -d "${DEFAULT_CLONE_DIR}/.git" ]]; then
        printf '\033[36m[i]\033[0m Найден существующий клон %s — обновляю...\n' "$DEFAULT_CLONE_DIR"
        git -C "$DEFAULT_CLONE_DIR" pull --ff-only || true
    elif [[ -e "$DEFAULT_CLONE_DIR" ]]; then
        BACKUP_CLONE="${DEFAULT_CLONE_DIR}.bak-$(date +%Y%m%d-%H%M%S)"
        printf '\033[33m[!]\033[0m Каталог %s уже существует — переношу в %s\n' "$DEFAULT_CLONE_DIR" "$BACKUP_CLONE"
        mv "$DEFAULT_CLONE_DIR" "$BACKUP_CLONE"
        git clone --depth=1 --branch "$REPO_BRANCH" "$REPO_URL" "$DEFAULT_CLONE_DIR"
    else
        git clone --depth=1 --branch "$REPO_BRANCH" "$REPO_URL" "$DEFAULT_CLONE_DIR"
    fi

    chmod +x "${DEFAULT_CLONE_DIR}/install.sh"
    if [[ ! -t 0 && -r /dev/tty ]]; then
        exec "${DEFAULT_CLONE_DIR}/install.sh" "$@" </dev/tty
    fi
    exec "${DEFAULT_CLONE_DIR}/install.sh" "$@"
fi

# Reconnect stdin to /dev/tty if invoked as `curl ... | bash` with tty available
if [[ ! -t 0 && -r /dev/tty ]]; then
    exec </dev/tty
fi

BACKUP_ROOT="${HOME}/.config-backup-kez-dots/$(date +%Y%m%d-%H%M%S)"
CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"
DATA_HOME="${XDG_DATA_HOME:-${HOME}/.local/share}"
BIN_HOME="${HOME}/.local/bin"

INSTALL_MODE="symlink"   # symlink | copy
DRY_RUN=false
AUTO_YES=false
SKIP_PACKAGES=false
NON_INTERACTIVE=false
DO_UPDATE=false

if [[ -t 1 ]]; then
    BOLD=$'\033[1m'
    DIM=$'\033[2m'
    RESET=$'\033[0m'
    CYAN=$'\033[36m'
    GREEN=$'\033[32m'
    YELLOW=$'\033[33m'
    RED=$'\033[31m'
else
    BOLD="" DIM="" RESET="" CYAN="" GREEN="" YELLOW="" RED=""
fi

MODULE_IDS=(
    "core"
    "wallpapers"
    "terminal"
    "visuals"
    "theme_sync"
    "glock_kill"
    "keztify"
    "lumi_toggle"
    "roxy_widget"
    "packages"
)

declare -A MODULE_NAME=(
    [core]="Hyprland + Colorshell (Dynamic Island, курсор, шрифты, настройки)"
    [wallpapers]="Обои (~/wallpapers)"
    [terminal]="Терминал и CLI (kitty, fish, starship, fastfetch)"
    [visuals]="Визуал и цвета (cava, pywal16 шаблоны и палитры)"
    [theme_sync]="Синк тем и скриншоты (sync-*-theme, systemd, kdeglobals)"
    [glock_kill]="Extras: glock-kill (CS2 AWP-kill оверлей на Alt+F4)"
    [keztify]="Extras: keztify (интеграция Keztify: toggle-скрипт и systemd-демон)"
    [lumi_toggle]="Extras: lumi-toggle (скрипт переключения Lumi)"
    [roxy_widget]="Extras: roxy-widget (сохранение позиции виджета)"
    [packages]="Установить недостающие пакеты (pacman + AUR/libastal)"
)

declare -A MODULE_SELECTED=(
    [core]=1
    [wallpapers]=1
    [terminal]=1
    [visuals]=1
    [theme_sync]=1
    [glock_kill]=0
    [keztify]=1
    [lumi_toggle]=0
    [roxy_widget]=0
    [packages]=1
)

log_info()  { printf '%s[i]%s %s\n' "$CYAN" "$RESET" "$*"; }
log_ok()    { printf '%s[✓]%s %s\n' "$GREEN" "$RESET" "$*"; }
log_warn()  { printf '%s[!]%s %s\n' "$YELLOW" "$RESET" "$*"; }
log_err()   { printf '%s[✗]%s %s\n' "$RED" "$RESET" "$*" >&2; }

usage() {
    cat <<EOF
Использование: ./install.sh [опции]

Опции:
  --all              Выбрать все модули (включая extras) без меню
  --only=LIST        Выбрать конкретные модули через запятую
                     Доступные: ${MODULE_IDS[*]}
  --copy             Копировать файлы вместо создания симлинков
  --symlink          Создавать симлинки (по умолчанию)
  --no-packages      Не устанавливать системные и AUR-пакеты
  --update, -u       Обновить клон (git pull), проверить пакеты и перезагрузить shell
  --yes, -y          Автоматически подтверждать все вопросы (удобно для CI / авто)
  --dry-run          Показать действия без изменений на диске
  --help, -h         Показать эту справку
EOF
}

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --all)
                for id in "${MODULE_IDS[@]}"; do
                    MODULE_SELECTED[$id]=1
                done
                NON_INTERACTIVE=true
                ;;
            --only=*)
                local raw="${1#--only=}"
                for id in "${MODULE_IDS[@]}"; do
                    MODULE_SELECTED[$id]=0
                done
                IFS=',' read -r -a chosen <<< "$raw"
                for id in "${chosen[@]}"; do
                    if [[ -z "${MODULE_NAME[$id]+x}" ]]; then
                        log_err "Неизвестный модуль: $id"
                        exit 1
                    fi
                    MODULE_SELECTED[$id]=1
                done
                NON_INTERACTIVE=true
                ;;
            --copy)
                INSTALL_MODE="copy"
                ;;
            --symlink)
                INSTALL_MODE="symlink"
                ;;
            --no-packages)
                SKIP_PACKAGES=true
                MODULE_SELECTED[packages]=0
                ;;
            --update|-u)
                DO_UPDATE=true
                NON_INTERACTIVE=true
                ;;
            --yes|-y)
                AUTO_YES=true
                ;;
            --dry-run)
                DRY_RUN=true
                ;;
            --help|-h)
                usage
                exit 0
                ;;
            *)
                log_err "Неизвестный аргумент: $1"
                usage
                exit 1
                ;;
        esac
        shift
    done
    if [[ "$SKIP_PACKAGES" == true ]]; then
        MODULE_SELECTED[packages]=0
    fi
}

print_banner() {
    printf '%s' "$CYAN$BOLD"
    cat <<'EOF'
 _                 _       _       
| | _____ ____    __| | ___ | |_ ___ 
| |/ / _ \_  /___/ _` |/ _ \| __/ __|
|   <  __// /___| (_| | (_) | |_\__ \
|_|\_\___/___|   \__,_|\___/ \__|___/
EOF
    printf '%s\n' "$RESET"
    printf '  %skezz dot'\''s · Arch Linux + Hyprland (Lua) + Colorshell M3D%s\n\n' "$DIM" "$RESET"
}

interactive_menu() {
    while true; do
        printf '\n%sВыбери модули для установки:%s\n\n' "$BOLD" "$RESET"
        local i=1
        for id in "${MODULE_IDS[@]}"; do
            local mark="[ ]"
            local color="$DIM"
            if [[ "${MODULE_SELECTED[$id]}" -eq 1 ]]; then
                mark="${GREEN}[x]${RESET}"
                color="$RESET"
            fi
            printf '  %s%d)%s %b %b%s%b\n' "$CYAN" "$i" "$RESET" "$mark" "$color" "${MODULE_NAME[$id]}" "$RESET"
            ((i++))
        done

        printf '\n  %sРежим:%s %s  %s(набери m для смены symlink/copy)%s\n' \
            "$BOLD" "$RESET" "$INSTALL_MODE" "$DIM" "$RESET"
        printf '  %sКоманды:%s номера через пробел (напр. 1 6) | %sa%s — всё | %sr%s — база | %sn%s — ничего | %sEnter%s — старт | %sq%s — выход\n' \
            "$DIM" "$RESET" "$CYAN" "$RESET" "$CYAN" "$RESET" "$CYAN" "$RESET" "$GREEN" "$RESET" "$RED" "$RESET"

        local input
        if ! read -rp "  > " input; then
            exit 1
        fi

        [[ -z "$input" ]] && break

        case "$input" in
            q|Q)
                log_info "Установка отменена."
                exit 0
                ;;
            a|A)
                for id in "${MODULE_IDS[@]}"; do MODULE_SELECTED[$id]=1; done
                ;;
            n|N)
                for id in "${MODULE_IDS[@]}"; do MODULE_SELECTED[$id]=0; done
                ;;
            r|R)
                for id in "${MODULE_IDS[@]}"; do MODULE_SELECTED[$id]=0; done
                for id in core wallpapers terminal visuals theme_sync packages; do MODULE_SELECTED[$id]=1; done
                ;;
            m|M)
                if [[ "$INSTALL_MODE" == "symlink" ]]; then INSTALL_MODE="copy"; else INSTALL_MODE="symlink"; fi
                ;;
            *)
                for tok in $input; do
                    if [[ "$tok" =~ ^[0-9]+$ ]] && (( tok >= 1 && tok <= ${#MODULE_IDS[@]} )); then
                        local id="${MODULE_IDS[$((tok - 1))]}"
                        MODULE_SELECTED[$id]=$(( 1 - MODULE_SELECTED[$id] ))
                    else
                        log_warn "Пропущен неизвестный ввод: $tok"
                    fi
                done
                ;;
        esac
    done
}

confirm_prompt() {
    local msg="$1"
    local default="${2:-Y}"
    if [[ "$AUTO_YES" == true ]]; then
        return 0
    fi
    local hint="[Y/n]"
    [[ "$default" == "N" ]] && hint="[y/N]"
    local reply
    if ! read -rp "  $msg $hint: " reply; then
        [[ "$default" == "Y" ]]
        return
    fi
    reply="${reply:-$default}"
    [[ "$reply" =~ ^[YyДд]$ ]]
}

run_cmd() {
    if [[ "$DRY_RUN" == true ]]; then
        printf '  %s[dry-run]%s %s\n' "$DIM" "$RESET" "$*"
    else
        "$@"
    fi
}

backup_path() {
    local target="$1"
    if [[ -e "$target" || -L "$target" ]]; then
        local rel="${target#${HOME}/}"
        local dest="${BACKUP_ROOT}/${rel}"
        log_warn "Бэкап существующего пути: $target -> $dest"
        if [[ "$DRY_RUN" == false ]]; then
            mkdir -p "$(dirname "$dest")"
            mv "$target" "$dest"
        fi
    fi
}

deploy_item() {
    local src_rel="$1"
    local dst="$2"
    local src="${SCRIPT_DIR}/${src_rel}"

    if [[ ! -e "$src" ]]; then
        log_warn "Не найден источник: $src"
        return 0
    fi

    if [[ "$INSTALL_MODE" == "symlink" ]]; then
        if [[ -L "$dst" && "$(readlink -f "$dst" || true)" == "$(readlink -f "$src" || true)" ]]; then
            log_ok "Уже связано: $dst"
            return 0
        fi
        backup_path "$dst"
        if [[ "$DRY_RUN" == false ]]; then
            mkdir -p "$(dirname "$dst")"
            ln -s "$src" "$dst"
        fi
        log_ok "Symlink: $dst -> $src"
    else
        backup_path "$dst"
        if [[ "$DRY_RUN" == false ]]; then
            mkdir -p "$(dirname "$dst")"
            cp -a "$src" "$dst"
        fi
        log_ok "Copy: $src -> $dst"
    fi
}

deploy_dir_contents() {
    local src_dir_rel="$1"
    local dst_dir="$2"
    local make_exec="${3:-false}"
    local src_dir="${SCRIPT_DIR}/${src_dir_rel}"

    [[ -d "$src_dir" ]] || return 0
    [[ "$DRY_RUN" == false ]] && mkdir -p "$dst_dir"

    local item
    for item in "$src_dir"/*; do
        [[ -e "$item" ]] || continue
        local base
        base="$(basename "$item")"
        [[ "$base" == "__pycache__" ]] && continue
        deploy_item "${src_dir_rel}/${base}" "${dst_dir}/${base}"
        if [[ "$make_exec" == true && "$DRY_RUN" == false && -f "$item" ]]; then
            chmod +x "$item" 2>/dev/null || true
            [[ -e "${dst_dir}/${base}" ]] && chmod +x "${dst_dir}/${base}" 2>/dev/null || true
        fi
    done
}

bootstrap_aur_helper() {
    if command -v yay >/dev/null 2>&1; then
        printf '%s' "yay"
        return 0
    fi
    if command -v paru >/dev/null 2>&1; then
        printf '%s' "paru"
        return 0
    fi
    if [[ "$DRY_RUN" == true ]]; then
        printf '%s' "yay"
        return 0
    fi
    log_warn "AUR-помощник (yay / paru) не найден."
    log_info "Он необходим для установки libastal-*-git и python-pywal16."
    if confirm_prompt "Автоматически собрать и установить yay-bin из AUR?" "Y"; then
        local tmpdir
        tmpdir="$(mktemp -d)"
        sudo pacman -S --needed --noconfirm base-devel git
        git clone --depth=1 https://aur.archlinux.org/yay-bin.git "$tmpdir/yay-bin"
        (cd "$tmpdir/yay-bin" && makepkg -si --noconfirm)
        rm -rf "$tmpdir"
        if command -v yay >/dev/null 2>&1; then
            printf '%s' "yay"
            return 0
        fi
    fi
    return 1
}

install_core() {
    log_info "Установка Core (Hyprland + Colorshell + курсор + шрифты)..."
    deploy_item "core/hypr" "${CONFIG_HOME}/hypr"
    deploy_item "core/colorshell" "${CONFIG_HOME}/colorshell"
    deploy_dir_contents "core/colorshell-bin" "$BIN_HOME" true
    deploy_dir_contents "core/colorshell-share" "${DATA_HOME}/colorshell" false
    deploy_dir_contents "core/icons" "${DATA_HOME}/icons" false
    deploy_dir_contents "core/color-schemes" "${DATA_HOME}/color-schemes" false
    deploy_dir_contents "core/fonts" "${HOME}/.fonts" false

    if [[ "$DRY_RUN" == false ]]; then
        mkdir -p "${HOME}/.icons" "${HOME}/.local/state/colorshell" "${HOME}/wallpapers"
        ln -sfn "${DATA_HOME}/icons/Colorshell-Dynamic" "${HOME}/.icons/Colorshell-Dynamic"
        chmod +x "${SCRIPT_DIR}/terminal/kitty/codex-draft" 2>/dev/null || true
        if command -v xdg-user-dirs-update >/dev/null 2>&1; then
            xdg-user-dirs-update >/dev/null 2>&1 || true
        fi
        if command -v fc-cache >/dev/null 2>&1; then
            fc-cache -f "${HOME}/.fonts" >/dev/null 2>&1 || true
        fi
    fi

    # Mask dunst.service so colorshell handles notifications cleanly
    if command -v systemctl >/dev/null 2>&1; then
        local dunst_link="${CONFIG_HOME}/systemd/user/dunst.service"
        if [[ ! -L "$dunst_link" ]]; then
            if [[ "$DRY_RUN" == false ]]; then
                mkdir -p "${CONFIG_HOME}/systemd/user"
                ln -sf /dev/null "$dunst_link"
            fi
            log_ok "Отключён конфликтный dunst.service (-> /dev/null)"
        fi
    fi
}

install_wallpapers() {
    log_info "Установка обоев в ${HOME}/wallpapers..."
    deploy_dir_contents "wallpapers" "${HOME}/wallpapers" false
}

install_terminal() {
    log_info "Установка терминала и CLI (kitty, fish, starship, fastfetch)..."
    deploy_item "terminal/kitty" "${CONFIG_HOME}/kitty"
    deploy_item "terminal/fish" "${CONFIG_HOME}/fish"
    deploy_item "terminal/starship.toml" "${CONFIG_HOME}/starship.toml"
    deploy_item "terminal/fastfetch" "${CONFIG_HOME}/fastfetch"

    if command -v fish >/dev/null 2>&1 && [[ "${SHELL:-}" != */fish ]] && [[ "$NON_INTERACTIVE" == false ]]; then
        if confirm_prompt "Сделать fish оболочкой по умолчанию (chsh)?" "N"; then
            run_cmd chsh -s "$(command -v fish)"
            log_ok "Оболочка по умолчанию переключена на fish"
        fi
    fi
}

install_visuals() {
    log_info "Установка cava и pywal16 шаблонов..."
    deploy_item "terminal/cava" "${CONFIG_HOME}/cava"
    deploy_item "terminal/wal" "${CONFIG_HOME}/wal"
}

install_theme_sync() {
    log_info "Установка скриптов синхронизации тем и скриншотов..."
    deploy_dir_contents "theme-sync/bin" "$BIN_HOME" true
    deploy_dir_contents "theme-sync/systemd" "${CONFIG_HOME}/systemd/user" false
    deploy_item "theme-sync/kdeglobals" "${CONFIG_HOME}/kdeglobals"
    deploy_item "theme-sync/dolphinrc" "${CONFIG_HOME}/dolphinrc"

    if [[ "$DRY_RUN" == false && -x "${BIN_HOME}/sync-cursor-theme" ]]; then
        "${BIN_HOME}/sync-cursor-theme" >/dev/null 2>&1 || true
    fi

    if command -v systemctl >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
        if [[ "$NON_INTERACTIVE" == true ]] || confirm_prompt "Включить авто-синхронизацию тем (systemd user path units)?" "Y"; then
            run_cmd systemctl --user daemon-reload
            for unit in colorshell-firefox-sync.path colorshell-ayugram-sync.path colorshell-axiom-sync.path; do
                run_cmd systemctl --user enable --now "$unit" || true
            done
            log_ok "Systemd user path юниты активированы"
        fi
    fi
}

install_glock_kill() {
    log_info "Установка glock-kill (Alt+F4 оверлей)..."
    deploy_dir_contents "extras/glock-kill/bin" "$BIN_HOME" true
    deploy_item "extras/glock-kill/share" "${DATA_HOME}/glock-kill"
}

install_keztify() {
    log_info "Установка интеграции Keztify..."
    deploy_dir_contents "extras/keztify-toggle/bin" "$BIN_HOME" true
    deploy_dir_contents "extras/keztify-toggle/systemd" "${CONFIG_HOME}/systemd/user" false
    if [[ "$DRY_RUN" == false && -x "${BIN_HOME}/keztifyd" ]] && command -v systemctl >/dev/null 2>&1; then
        systemctl --user daemon-reload >/dev/null 2>&1 || true
        systemctl --user enable --now keztifyd.service >/dev/null 2>&1 || true
    fi
}

install_lumi_toggle() {
    log_info "Установка lumi-toggle..."
    deploy_dir_contents "extras/lumi-toggle/bin" "$BIN_HOME" true
}

install_roxy_widget() {
    log_info "Установка roxy-widget конфига..."
    deploy_item "extras/roxy-widget" "${CONFIG_HOME}/roxy-widget"
}

install_packages() {
    if ! command -v pacman >/dev/null 2>&1; then
        log_warn "pacman не найден — автоустановка пакетов пропущена (только Arch-based дистрибутивы)."
        return 0
    fi

    local -a repo_pkgs=()
    local -a aur_pkgs=()

    if [[ "${MODULE_SELECTED[core]}" -eq 1 ]]; then
        repo_pkgs+=(
            hyprland hyprpaper hyprpicker gjs libadwaita gtk4 gtk4-layer-shell
            glycin glycin-gtk4 libsoup3 libnm networkmanager upower
            socat libnotify wireplumber pipewire-pulse brightnessctl
            network-manager-applet playerctl adwaita-fonts ttf-roboto noto-fonts-emoji
            xdg-user-dirs xdg-utils python patch python-gobject python-cairo
            gsettings-desktop-schemas glslang ffmpeg grim slurp wl-clipboard
            libpulse sound-theme-freedesktop curl git pciutils jq python-pillow
        )
        aur_pkgs+=(
            libastal-io-git libastal-4-git libastal-apps-git
            libastal-battery-git libastal-bluetooth-git libastal-hyprland-git
            libastal-mpris-git libastal-network-git libastal-notifd-git
            libastal-tray-git libastal-wireplumber-git
        )
        if [[ "$NON_INTERACTIVE" == false ]] && confirm_prompt "Добавить hyprlock (экран блокировки)?" "Y"; then
            repo_pkgs+=(hyprlock)
        fi
    fi

    if [[ "${MODULE_SELECTED[terminal]}" -eq 1 ]]; then
        repo_pkgs+=(kitty fish starship fastfetch eza bat python wl-clipboard)
    fi

    if [[ "${MODULE_SELECTED[visuals]}" -eq 1 ]]; then
        repo_pkgs+=(cava)
        aur_pkgs+=(python-pywal16)
    fi

    if [[ "${MODULE_SELECTED[theme_sync]}" -eq 1 ]]; then
        repo_pkgs+=(grim slurp wl-clipboard python python-pillow librsvg hyprcursor dolphin)
    fi

    if [[ "${MODULE_SELECTED[glock_kill]}" -eq 1 ]]; then
        repo_pkgs+=(python python-gobject python-pillow gtk4 gtk4-layer-shell)
    fi

    local -a missing_repo=()
    local -a missing_aur=()
    local pkg

    for pkg in "${repo_pkgs[@]}"; do
        pacman -Qi "$pkg" >/dev/null 2>&1 || missing_repo+=("$pkg")
    done

    for pkg in "${aur_pkgs[@]}"; do
        pacman -Qi "$pkg" >/dev/null 2>&1 || missing_aur+=("$pkg")
    done

    if (( ${#missing_repo[@]} > 0 )); then
        mapfile -t missing_repo < <(printf '%s\n' "${missing_repo[@]}" | awk '!seen[$0]++')
        log_info "Недостающие официальные пакеты (${#missing_repo[@]}): ${missing_repo[*]}"
        if confirm_prompt "Установить через sudo pacman?" "Y"; then
            run_cmd sudo pacman -S --needed --noconfirm "${missing_repo[@]}"
        fi
    else
        log_ok "Все официальные пакеты уже установлены."
    fi

    if (( ${#missing_aur[@]} > 0 )); then
        mapfile -t missing_aur < <(printf '%s\n' "${missing_aur[@]}" | awk '!seen[$0]++')
        log_info "Недостающие AUR-пакеты (${#missing_aur[@]}): ${missing_aur[*]}"
        local aur_helper=""
        if aur_helper="$(bootstrap_aur_helper)"; then
            if confirm_prompt "Установить AUR-пакеты через ${aur_helper}?" "Y"; then
                if [[ "$aur_helper" == "yay" ]]; then
                    run_cmd yay -S --needed --noconfirm --answerdiff None --answerclean None "${missing_aur[@]}"
                else
                    run_cmd paru -S --needed --noconfirm --skipreview "${missing_aur[@]}"
                fi
            fi
        else
            log_warn "AUR-пакеты не установлены. Установи вручную: ${missing_aur[*]}"
        fi
    else
        log_ok "Все необходимые AUR-пакеты (libastal, pywal16) уже установлены."
    fi
}

main() {
    parse_args "$@"
    print_banner

    if [[ "$DO_UPDATE" == true && -d "${SCRIPT_DIR}/.git" ]]; then
        log_info "Обновление репозитория в ${SCRIPT_DIR}..."
        run_cmd git -C "$SCRIPT_DIR" pull --ff-only
    fi

    if [[ "$NON_INTERACTIVE" == false ]]; then
        interactive_menu
    fi

    printf '\n%sПлан установки:%s\n' "$BOLD" "$RESET"
    local any_selected=false
    for id in "${MODULE_IDS[@]}"; do
        if [[ "${MODULE_SELECTED[$id]}" -eq 1 ]]; then
            printf '  %s+%s %s\n' "$GREEN" "$RESET" "${MODULE_NAME[$id]}"
            any_selected=true
        fi
    done
    if [[ "$any_selected" == false ]]; then
        log_warn "Ни один модуль не выбран. Выход."
        exit 0
    fi
    printf '  %sРежим файлов:%s %s\n\n' "$BOLD" "$RESET" "$INSTALL_MODE"

    if [[ "$NON_INTERACTIVE" == false ]] && ! confirm_prompt "Начать установку?" "Y"; then
        log_info "Отменено пользователем."
        exit 0
    fi

    [[ "${MODULE_SELECTED[packages]}" -eq 1 ]]      && install_packages
    [[ "${MODULE_SELECTED[core]}" -eq 1 ]]          && install_core
    [[ "${MODULE_SELECTED[wallpapers]}" -eq 1 ]]    && install_wallpapers
    [[ "${MODULE_SELECTED[terminal]}" -eq 1 ]]      && install_terminal
    [[ "${MODULE_SELECTED[visuals]}" -eq 1 ]]       && install_visuals
    [[ "${MODULE_SELECTED[theme_sync]}" -eq 1 ]]    && install_theme_sync
    [[ "${MODULE_SELECTED[glock_kill]}" -eq 1 ]]    && install_glock_kill
    [[ "${MODULE_SELECTED[keztify]}" -eq 1 ]]       && install_keztify
    [[ "${MODULE_SELECTED[lumi_toggle]}" -eq 1 ]] && install_lumi_toggle
    [[ "${MODULE_SELECTED[roxy_widget]}" -eq 1 ]]   && install_roxy_widget

    if [[ "$DO_UPDATE" == true && "$DRY_RUN" == false ]]; then
        command -v hyprctl >/dev/null 2>&1 && hyprctl reload >/dev/null 2>&1 || true
        [[ -x "${BIN_HOME}/colorshell" ]] && pgrep -f 'colorshell' >/dev/null 2>&1 && "${BIN_HOME}/colorshell" reload >/dev/null 2>&1 || true
    fi

    printf '\n%s%sГотово!%s\n' "$GREEN" "$BOLD" "$RESET"
    if [[ -d "$BACKUP_ROOT" ]]; then
        log_info "Бэкапы старых конфигов сохранены в: $BACKUP_ROOT"
    fi
    if [[ ":${PATH}:" != *":${BIN_HOME}:"* ]]; then
        log_info "Добавь ${BIN_HOME} в PATH (в fish/hyprland уже прописано автоматически)."
    fi
    log_info "Запусти Hyprland или выполни '${BIN_HOME}/colorshell' / 'hyprctl reload'."
}

main "$@"
