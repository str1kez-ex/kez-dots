#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# kez-dots interactive installer
# Modular Arch + Hyprland + Colorshell (Dynamic Island) dotfiles setup
# ==============================================================================

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_ROOT="${HOME}/.config-backup-kez-dots/$(date +%Y%m%d-%H%M%S)"
CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"
DATA_HOME="${XDG_DATA_HOME:-${HOME}/.local/share}"
BIN_HOME="${HOME}/.local/bin"

INSTALL_MODE="symlink"   # symlink | copy
DRY_RUN=false
AUTO_YES=false
SKIP_PACKAGES=false
NON_INTERACTIVE=false

# Colors
if [[ -t 1 ]]; then
    BOLD=$'\033[1m'
    DIM=$'\033[2m'
    RESET=$'\033[0m'
    CYAN=$'\033[36m'
    GREEN=$'\033[32m'
    YELLOW=$'\033[33m'
    RED=$'\033[31m'
    BLUE=$'\033[34m'
else
    BOLD="" DIM="" RESET="" CYAN="" GREEN="" YELLOW="" RED="" BLUE=""
fi

# Module registry (ordered)
MODULE_IDS=(
    "core"
    "wallpapers"
    "terminal"
    "visuals"
    "theme_sync"
    "glock_kill"
    "dotify_toggle"
    "roxy_widget"
    "packages"
)

declare -A MODULE_NAME=(
    [core]="Hyprland + Colorshell (Dynamic Island, курсор, шрифты)"
    [wallpapers]="Обои (~/wallpapers)"
    [terminal]="Терминал и CLI (kitty, fish, starship, fastfetch)"
    [visuals]="Визуал и цвета (cava, pywal16 шаблоны и палитры)"
    [theme_sync]="Синк тем и скриншоты (sync-*-theme, systemd, kdeglobals)"
    [glock_kill]="Extras: glock-kill (CS2 AWP-kill оверлей на Alt+F4)"
    [dotify_toggle]="Extras: dotify-toggle (скрипт переключения Dotify)"
    [roxy_widget]="Extras: roxy-widget (сохранение позиции виджета)"
    [packages]="Установить недостающие пакеты (pacman / yay)"
)

# Default selections (1 = selected, 0 = unselected)
declare -A MODULE_SELECTED=(
    [core]=1
    [wallpapers]=1
    [terminal]=1
    [visuals]=1
    [theme_sync]=1
    [glock_kill]=0
    [dotify_toggle]=0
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
  --no-packages      Не устанавливать системные пакеты
  --yes, -y          Автоматически подтверждать установку
  --dry-run          Показать действия без реальных изменений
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
    printf '  %sHyprland (Lua) + Colorshell + Dynamic Island + Wallpapers%s\n\n' "$DIM" "$RESET"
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
        printf '  %sКоманды:%s номера через пробел (напр. 1 6) — переключить | %sa%s — всё | %sr%s — база | %sn%s — ничего | %sEnter%s — начать | %sq%s — выход\n' \
            "$DIM" "$RESET" "$CYAN" "$RESET" "$CYAN" "$RESET" "$CYAN" "$RESET" "$GREEN" "$RESET" "$RED" "$RESET"

        local input
        read -rp "  > " input || exit 1

        if [[ -z "$input" ]]; then
            break
        fi

        case "$input" in
            q|Q)
                log_info "Установка отменена."
                exit 0
                ;;
            a|A)
                for id in "${MODULE_IDS[@]}"; do
                    MODULE_SELECTED[$id]=1
                done
                ;;
            n|N)
                for id in "${MODULE_IDS[@]}"; do
                    MODULE_SELECTED[$id]=0
                done
                ;;
            r|R)
                for id in "${MODULE_IDS[@]}"; do
                    MODULE_SELECTED[$id]=0
                done
                for id in core wallpapers terminal visuals theme_sync packages; do
                    MODULE_SELECTED[$id]=1
                done
                ;;
            m|M)
                if [[ "$INSTALL_MODE" == "symlink" ]]; then
                    INSTALL_MODE="copy"
                else
                    INSTALL_MODE="symlink"
                fi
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
    read -rp "  $msg $hint: " reply || return 1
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

    if [[ ! -d "$src_dir" ]]; then
        return 0
    fi

    if [[ "$DRY_RUN" == false ]]; then
        mkdir -p "$dst_dir"
    fi

    local item
    for item in "$src_dir"/*; do
        [[ -e "$item" ]] || continue
        local base
        base="$(basename "$item")"
        [[ "$base" == "__pycache__" ]] && continue
        local rel="${src_dir_rel}/${base}"
        deploy_item "$rel" "${dst_dir}/${base}"
        if [[ "$make_exec" == true && "$DRY_RUN" == false && -f "$item" ]]; then
            chmod +x "$item" 2>/dev/null || true
            [[ -f "${dst_dir}/${base}" ]] && chmod +x "${dst_dir}/${base}" 2>/dev/null || true
        fi
    done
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

    # Expose Colorshell-Dynamic in ~/.icons as well for XWayland/GTK compatibility
    if [[ "$DRY_RUN" == false ]]; then
        mkdir -p "${HOME}/.icons"
        ln -sfn "${DATA_HOME}/icons/Colorshell-Dynamic" "${HOME}/.icons/Colorshell-Dynamic"
        if command -v fc-cache >/dev/null 2>&1; then
            fc-cache -f "${HOME}/.fonts" >/dev/null 2>&1 || true
        fi
    fi

    # Mask dunst.service so colorshell handles notifications without conflict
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

install_dotify_toggle() {
    log_info "Установка dotify-toggle..."
    deploy_dir_contents "extras/dotify-toggle/bin" "$BIN_HOME" true
}

install_roxy_widget() {
    log_info "Установка roxy-widget конфига..."
    deploy_item "extras/roxy-widget" "${CONFIG_HOME}/roxy-widget"
}

install_packages() {
    if ! command -v pacman >/dev/null 2>&1; then
        log_warn "pacman не найден — пропуск автоустановки пакетов (доступно только на Arch-based дистрибутивах)."
        return 0
    fi

    local -a repo_pkgs=()
    local -a aur_pkgs=()

    if [[ "${MODULE_SELECTED[core]}" -eq 1 ]]; then
        repo_pkgs+=(
            hyprland hyprpaper hyprpicker gjs libadwaita socat libnotify
            wireplumber brightnessctl network-manager-applet playerctl
            adwaita-fonts ttf-roboto xdg-user-dirs python patch
            python-gobject python-cairo gtk4 gsettings-desktop-schemas glslang
        )
        if [[ "$NON_INTERACTIVE" == false ]] && confirm_prompt "Добавить hyprlock для экрана блокировки?" "Y"; then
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
        if ! pacman -Qi "$pkg" >/dev/null 2>&1; then
            missing_repo+=("$pkg")
        fi
    done

    for pkg in "${aur_pkgs[@]}"; do
        if ! pacman -Qi "$pkg" >/dev/null 2>&1; then
            missing_aur+=("$pkg")
        fi
    done

    # Deduplicate arrays
    if (( ${#missing_repo[@]} > 0 )); then
        mapfile -t missing_repo < <(printf '%s\n' "${missing_repo[@]}" | awk '!seen[$0]++')
        log_info "Недостающие официальные пакеты: ${missing_repo[*]}"
        if confirm_prompt "Установить через sudo pacman?" "Y"; then
            run_cmd sudo pacman -S --needed --noconfirm "${missing_repo[@]}"
        fi
    else
        log_ok "Все необходимые пакеты из официальных репозиториев уже установлены."
    fi

    if (( ${#missing_aur[@]} > 0 )); then
        mapfile -t missing_aur < <(printf '%s\n' "${missing_aur[@]}" | awk '!seen[$0]++')
        local aur_helper=""
        if command -v yay >/dev/null 2>&1; then
            aur_helper="yay"
        elif command -v paru >/dev/null 2>&1; then
            aur_helper="paru"
        fi

        if [[ -n "$aur_helper" ]]; then
            log_info "Недостающие AUR-пакеты: ${missing_aur[*]}"
            if confirm_prompt "Установить через ${aur_helper}?" "Y"; then
                run_cmd "$aur_helper" -S --needed --noconfirm "${missing_aur[@]}"
            fi
        else
            log_warn "AUR helper (yay/paru) не найден. Установи вручную: ${missing_aur[*]}"
        fi
    fi
}

main() {
    parse_args "$@"
    print_banner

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
    [[ "${MODULE_SELECTED[dotify_toggle]}" -eq 1 ]] && install_dotify_toggle
    [[ "${MODULE_SELECTED[roxy_widget]}" -eq 1 ]]   && install_roxy_widget

    printf '\n%s%sГотово!%s\n' "$GREEN" "$BOLD" "$RESET"
    if [[ -d "$BACKUP_ROOT" ]]; then
        log_info "Бэкапы старых файлов сохранены в: $BACKUP_ROOT"
    fi
    log_info "Перезапусти Hyprland или выполни 'colorshell' / 'hyprctl reload' для применения изменений."
}

main "$@"
