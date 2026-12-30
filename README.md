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

## Быстрая установка

```bash
git clone https://github.com/str1kez-ex/kez-dots.git ~/kez-dots
cd ~/kez-dots
chmod +x install.sh
./install.sh
```

В интерактивном меню можно:
- включать и отключать любые модули (`1..9`);
- переключаться между **симлинками** и **копированием** (`m`);
- автоматически доустановить недостающие пакеты через `pacman` / `yay` (список в [`packages.txt`](packages.txt));
- безопасно сохранить бэкап старых конфигов в `~/.config-backup-kez-dots/<дата>/`.

### Флаги для быстрой/автоматической установки

```bash
# Поставить только базу, обои и терминал без лишних вопросов
./install.sh --only=core,wallpapers,terminal --yes

# Поставить вообще всё (включая extras)
./install.sh --all --yes

# Проверить что сделает скрипт без изменений на диске
./install.sh --all --dry-run
```

## Основные горячие клавиши (`hyprland.lua`)

| Клавиши | Действие |
| --- | --- |
| `SUPER + Q` | Открыть терминал (`kitty`) |
| `SUPER + Space` | Colorshell Runner |
| `SUPER + N` | Панель управления (`Пульт / Запись / Устройства`) |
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

Откройте **Super + A → ИИ**. При наличии Codex CLI и отсутствии `agy` появятся кнопки Codex и OpenCode. При установленном `agy` сохраняется штатная вкладка. Для явного выбора задайте `hl.env("COLORSHELL_AI", "codex")` или `hl.env("COLORSHELL_AI", "agy")` в `~/.config/hypr/local.lua` и перезапустите Colorshell из окружения Hyprland.

В режиме Codex можно переключать провайдера, смотреть расход токенов, открывать историю и продолжать чат в терминале. Выбор сохраняется между запусками. Для OpenCode нужен совместимый CLI с базой `session_v2`. Если он отсутствует, кнопка установки запускает npm в терминале.

- Источники данных Codex — локальная база `state_*.sqlite` и журналы в `CODEX_HOME` (обычно `~/.codex`). Для OpenCode используется локальная база `opencode/opencode.db` в каталоге данных XDG. Обе базы открываются только для чтения.
- Лимиты Codex берутся из журналов. Лимиты OpenCode Go запрашиваются через CLI при открытии вкладки OpenCode.
- Патч применяется к распакованному JS в каталоге сеанса. Если он не подходит к новой сборке, запускатель оставляет штатную вкладку. Для проверки после обновления запустите `bash tests/check-colorshell.sh` (нужен Node.js).

### Мышь и мониторы

В **Super + N → Пульт** выберите «Мышь» или «Мониторы». Настройки включают ускорение, пересчёт чувствительности по DPI, прокрутку, курсор, режимы и расположение экранов, цвет и DDC/CI. Пересчёт DPI применяется к указателю рабочего стола. Аппаратный DPI мыши остаётся прежним.

Изменения раскладки экранов и указателя нужно подтвердить за 15 секунд. Если не подтверждать, вернутся прежние параметры. Подтверждённые настройки загружаются из `$XDG_STATE_HOME/colorshell` (обычно `~/.local/state/colorshell`) перед `local.lua`. Настройки из `local.lua` имеют приоритет.

Для курсора нужен модуль `theme-sync`. Для DDC/CI нужны `ddcutil`, доступ к устройству I²C и поддержка монитором. Изменения на странице DDC/CI сразу записываются в монитор. На них таймер подтверждения не распространяется.

### Уведомления

В `local.lua` можно задать переменные через `hl.env`. По умолчанию уведомления появляются на активном мониторе без дополнительного звука.

| Переменная | Назначение |
| --- | --- |
| `COLORSHELL_NOTIFICATION_MONITOR` | Имя выхода из `hyprctl monitors`. Если выход отключён, используется активный монитор. |
| `COLORSHELL_NOTIFICATION_SOUND` | Значение `1` включает звук через `paplay` из `libpulse` и `sound-theme-freedesktop`. |
| `COLORSHELL_NOTIFICATION_SINK` | Имя устройства из `pactl list short sinks`. По умолчанию используется текущий выход. |

### Ввод в терминале

В Fish **Ctrl + A** выделяет текущую команду. В Kitty с Codex CLI эта комбинация выделяет черновик. **Ctrl + C** копирует выделенный текст, **Backspace** удаляет его, **Esc** снимает выделение. Для длинных черновиков можно запускать `env VISUAL="$HOME/.config/kitty/codex-draft" codex`. Средняя кнопка мыши в Kitty включает и выключает автопрокрутку.
