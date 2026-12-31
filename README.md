# kez-dots

Модульные dotfiles для **Arch Linux + Hyprland (Lua)** с **Colorshell M3D** (Dynamic Island, **kezrun**, **Dock**, **Меню виджетов**, **Material 3 Expressive** настройки, системный трей, календарь с напоминаниями, погода в топ-баре), динамической генерацией палитры (`pywal16`), синхронизацией тем приложений и интерактивным установщиком.

## Что внутри

| Модуль | Содержимое | Куда ставится |
| --- | --- | --- |
| `core` | `hyprland.lua` (Kawase blur + правила окон), `hyprlock.conf`, `hyprpaper.conf`, `colorshell` + `resources.gresource`, курсор `Colorshell-Dynamic`, `Colorshell.colors`, шрифты | `~/.config/{hypr,colorshell}`, `~/.local/{bin,share}`, `~/.fonts` |
| `wallpapers` | Подборка из 100+ тёмных минималистичных и атмосферных обоев (1080p–4K) | `~/wallpapers` |
| `terminal` | `kitty`, `fish`, `starship.toml`, `fastfetch` (с логотипами) | `~/.config/{kitty,fish,fastfetch,starship.toml}` |
| `visuals` | `cava` (конфиг, темы, шейдеры) и шаблоны/схемы `pywal16` | `~/.config/{cava,wal}` |
| `theme-sync` | `sync-cursor-theme`, `sync-dolphin-theme`, `sync-firefox-theme`, `sync-ayugram-theme`, `sync-axiom-theme`, `screenshot-full`, `screenshot-region`, `systemd` user-юниты, `kdeglobals`, `dolphinrc` | `~/.local/bin`, `~/.config/systemd/user`, `~/.config/{kdeglobals,dolphinrc}` |
| `extras` *(опционально)* | `keztify-toggle` + `keztifyd.service`, `glock-kill` (`Alt+F4`), `lumi-toggle`, `roxy-widget` | `~/.local/bin`, `~/.config/systemd/user`, `~/.local/share/glock-kill`, `~/.config/roxy-widget` |

## Основные компоненты

- **Dynamic Island (`Super + A` / топ-бар)**: мягкая капсула в топ-баре с 144Hz аудио-волной, эмбиент-свечением, уведомлениями, плеером (MPRIS: Keztify, Lumi, браузеры), системным монитором, календарём с напоминаниями и вкладкой ИИ.
- **Погода в топ-баре и на столе**: общий `WeatherService` (Open-Meteo / wttr.in / Met.no) с отображением прямо в топ-баре и на рабочем столе.
- **`kezrun` (`Super + Space` / кнопка Dock)**: минималистичный раннер с поиском приложений, звёздочкой закрепления в Dock (`★` / `Ctrl+D`), действиями `>`, сменой пресетов темы `>theme`, буфером обмена `>clip`, обоями `#`, калькулятором и веб-поиском.
- **Нижний Dock**: включается в Настройках, поддерживает закреплённые и запущенные окна, бейджи количества окон и автоскрытие.
- **Меню виджетов (`colorshell widgets`)**: левая панель выбора стилей часов (`Stacked`, `Digital`, `Minimal`, `Oval Pill`, `Poster`), погоды, календаря, системного монитора, Cava и готовых макетов стола.
- **Настройки `kezz dot's` (`Super + I`)**: стиль Material 3 Expressive (`material3des`) без затемнения/прозрачности при редактировании.
- **Системный трей**: обновлённое всплывающее меню в стиле Dynamic Island с карточками приложений и контекстными меню.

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
| `SUPER + Space` | `kezrun` (лаунчер, команды `>`, темы `>theme`, закрепление в Dock) |
| `SUPER + M` | Открыть / свернуть музыкальный плеер (`keztify-toggle`) |
| `SUPER + N` / `SUPER + A` | Dynamic Island |
| `SUPER + I` | Глобальные настройки (`kezz dot's`, Material 3 Expressive) |
| `SUPER + R` | Запись отката (старт / стоп с последними настройками) |
| `SUPER + X` | Logout Menu |
| `SUPER + E` | Файловый менеджер (`hyprfm` / `dolphin-colorshell`) |
| `SUPER + C` | Закрыть окно |
| `ALT + F4` | `glock-kill` (если установлен) или закрыть окно |
| `SUPER + SHIFT + S` | Скриншот области в буфер (`screenshot-region`) |
| `Print` | Полный скриншот (`screenshot-full`) |
| `SUPER + V` / `SUPER + F` | Floating / Fullscreen |
| `ALT + SHIFT` | Переключение раскладки (`us, ru`) |

## Кастомизация и проверка

- В конце `~/.config/hypr/hyprland.lua` подхватывается `~/.config/hypr/local.lua` (`pcall(require, "local")`).
- Для проверки целостности сборки и скриптов запустите `bash tests/check-colorshell.sh` (нужен Node.js и Python 3).
