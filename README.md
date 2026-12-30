# kez-dots

Модульные dotfiles для **Arch Linux + Hyprland (Lua)** с **Colorshell** (включая **Dynamic Island**, лаунчер, центр управления, уведомления), динамической генерацией тем под обои (`pywal16`), синхронизацией тем приложений и интерактивным установщиком.

## Что внутри

| Модуль | Содержимое | Куда ставится |
| --- | --- | --- |
| `core` | `hyprland.lua`, `hyprlock.conf`, `hyprpaper.conf`, `colorshell` + `resources.gresource`, курсор `Colorshell-Dynamic`, `Colorshell.colors`, шрифты | `~/.config/{hypr,colorshell}`, `~/.local/{bin,share}`, `~/.fonts` |
| `wallpapers` | Подборка обоев (в т.ч. `detective-spiderman.jpg` по умолчанию) | `~/wallpapers` |
| `terminal` | `kitty`, `fish`, `starship.toml`, `fastfetch` (с логотипами) | `~/.config/{kitty,fish,fastfetch,starship.toml}` |
| `visuals` | `cava` (конфиг, темы, шейдеры) и шаблоны/схемы `pywal16` | `~/.config/{cava,wal}` |
| `theme-sync` | `sync-cursor-theme`, `sync-dolphin-theme`, `sync-firefox-theme`, `sync-ayugram-theme`, `sync-axiom-theme`, `screenshot-full`, `screenshot-region`, `systemd` user-юниты, `kdeglobals`, `dolphinrc` | `~/.local/bin`, `~/.config/systemd/user`, `~/.config/{kdeglobals,dolphinrc}` |
| `extras` *(опционально)* | `glock-kill` (CS2-оверлей на `Alt+F4`), `dotify-toggle`, `roxy-widget` | `~/.local/bin`, `~/.local/share/glock-kill`, `~/.config/roxy-widget` |

## Быстрая установка одной командой (из интернета)

На чистом Arch Linux (от обычного пользователя, не root):

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/str1kez-ex/kez-dots/main/install.sh)
```

Скрипт сам проверит `git`, склонирует репозиторий в `~/kez-dots`, предложит установить `yay` (для `libastal-*-git` и `python-pywal16`), поставит недостающие пакеты, создаст бэкапы старых конфигов и развернёт всё под текущего пользователя (`$HOME`).

### Ручное клонирование и флаги

```bash
git clone https://github.com/str1kez-ex/kez-dots.git ~/kez-dots
cd ~/kez-dots
./install.sh
```

```bash
# Поставить всё автоматически (включая extras и пакеты)
./install.sh --all --yes

# Поставить только базу, обои и терминал
./install.sh --only=core,wallpapers,terminal --yes

# Обновить установленный kez-dots из GitHub и перезагрузить shell
./install.sh --update --yes

# Проверить план установки без изменений на диске
./install.sh --all --dry-run
```

## Основные горячие клавиши (`hyprland.lua`)

| Клавиши | Действие |
| --- | --- |
| `SUPER + Q` | Открыть терминал (`kitty`) |
| `SUPER + Space` | Colorshell Runner |
| `SUPER + N` | Панель управления (`Пульт / Устройства / Запись`) |
| `SUPER + I` | Глобальные настройки (`kezz dot's`) |
| `SUPER + A` | Dynamic Island |
| `SUPER + R` | Запись отката (старт / стоп с последними настройками) |
| `SUPER + X` | Logout Menu |
| `SUPER + E` | Файловый менеджер (`hyprfm` / `dolphin-colorshell`) |
| `SUPER + C` | Закрыть окно |
| `ALT + F4` | `glock-kill` (если установлен) или закрыть окно |
| `SUPER + SHIFT + S` | Скриншот области в буфер (`screenshot-region`) |
| `Print` | Полный скриншот (`screenshot-full`) |
| `SUPER + V` / `SUPER + F` | Floating / Fullscreen |
| `ALT + SHIFT` | Переключение раскладки (`us, ru`) |

## Кастомизация под свой ПК

В конце `~/.config/hypr/hyprland.lua` автоматически подхватывается опциональный файл `~/.config/hypr/local.lua` (`pcall(require, "local")`), так что настройки мониторов и личные бинды можно вынести туда без конфликтов при `git pull`.

### ИИ в Dynamic Island

Откройте **Super + A → ИИ**. Встроена поддержка **Antigravity (`agy`)**, **Codex CLI** и **OpenCode** с переключением провайдера прямо в интерфейсе (выбор сохраняется в `~/.local/state/colorshell/ai-provider`). Для явного стартового режима можно задать `hl.env("COLORSHELL_AI", "agy" | "codex" | "opencode")` в `~/.config/hypr/local.lua`.

- Источники данных: для `agy` — локальные логи `~/.gemini/antigravity-cli`, для Codex — `state_*.sqlite` и журналы в `CODEX_HOME` (`~/.codex`), для OpenCode — `opencode/opencode.db` в `$XDG_DATA_HOME`. Базы Codex/OpenCode читаются в режиме только для чтения.
- Для проверки целостности сборки и скриптов запустите `bash tests/check-colorshell.sh` (нужен Node.js и Python 3).

### Глобальные настройки (`Super + I`) — экраны, мышь, курсор, цвет и DDC/CI

В **Super + I** (а также через быстрые кнопки в **Super + N**) доступны:
- **Мониторы**: визуальное перетаскивание экранов, штатные и принудительные кастомные режимы 50–75 Гц (`custom_modes.py`), масштаб, поворот/зеркало, 8/10 бит, VRR, программная цветокоррекция GLSL-шейдером по каждому экрану (`color.json` / `color.lua`) и прямое управление монитором по DDC/CI (`ddcutil`).
- **Ввод и курсор**: пересчёт чувствительности по DPI (`custom` кривая и коэффициент), пресеты ARDOR GAMING Fury, настройки колеса/фокуса/GTK double-click & drag, а также кастомный цвет и размер курсора (`theme-sync`) и автоскрытие курсора.
- Критичные изменения экрана и указателя защищены 15-секундным таймером подтверждения с автоматическим откатом. Подтверждённые параметры сохраняются в `~/.local/state/colorshell` и `~/.config/hypr/local.lua`.

### Уведомления

Настройки монитора и звука уведомлений доступны в **Super + I → Colorshell → Уведомления**, а также через переменные в `local.lua` (`hl.env`):

| Переменная | Назначение |
| --- | --- |
| `COLORSHELL_NOTIFICATION_MONITOR` | Имя выхода из `hyprctl monitors`. Если выход отключён, используется активный монитор. |
| `COLORSHELL_NOTIFICATION_SOUND` | Значение `1` включает звук через `paplay` (`0` выключает). |
| `COLORSHELL_NOTIFICATION_SINK` | Имя устройства из `pactl list short sinks`. По умолчанию используется текущий выход. |

### Ввод в терминале

В Fish **Ctrl + A** выделяет текущую команду. В Kitty с Codex CLI эта комбинация выделяет черновик. **Ctrl + C** копирует выделенный текст, **Backspace** удаляет его, **Esc** снимает выделение. Для длинных черновиков можно запускать `env VISUAL="$HOME/.config/kitty/codex-draft" codex`. Средняя кнопка мыши в Kitty включает и выключает автопрокрутку.
