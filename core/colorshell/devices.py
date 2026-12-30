#!/usr/bin/python3
import sys
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk

import device_backend as hw
from live_display import ColorPreview, HardwarePreview

CSS = b"""
window {background:#15121b; color:#f6eff6; font: 14px sans-serif;}
headerbar {background:#201c26; box-shadow:none; border:none; min-height:42px;}
.sidebar {background:#1c1922; padding:16px 12px;}
.panel {padding:20px 24px;}
.card {background:#241f2b; border:1px solid #342e3c; border-radius:17px; padding:14px 18px;}
.heading {font-size:23px; font-weight:800;}
.sub {color:#bdb2c5; font-size:13px;}
.caption {color:#e6a9e3; font-weight:bold; font-size:13px;}
button, entry, spinbutton {background:#36303f; color:#f8f2fa; border:0; border-radius:11px; box-shadow:none; padding:6px 12px;}
button:hover {background:#51435c;}
.sidebar button {background:transparent; padding:12px;}
.sidebar button:hover {background:#352e3d;}
.sidebar button.active {background:#562953; color:#ffdaf8;}
button.primary {background:#e5a5e0; color:#391238; font-weight:bold; padding:9px 18px;}
button.primary:hover {background:#f7c4ef;}
scale trough {background:#494052; min-height:6px; border-radius:8px;}
scale highlight, switch:checked {background:#d58cd2;}
scale slider {background:#ffe5fa; border:none; min-width:17px; min-height:17px;}
switch {border:none;}
.footer {padding:12px 24px; background:#201c26;}
.val {color:#f3beec; font-weight:bold; font-feature-settings:"tnum";}
popover contents, listview {background:#28232f; color:#f8f2fa;}
dropdown button {padding:7px 10px;}
"""
PAGES = {
    "mouse": ("Мышь", "input-mouse-symbolic"),
    "cursor": ("Курсор", "edit-select-all-symbolic"),
    "display": ("Мониторы", "video-display-symbolic"),
    "color": ("Цвет", "applications-graphics-symbolic"),
    "hardware": ("DDC/CI", "preferences-system-symbolic"),
}


def box(vertical=False, spacing=10, style=None):
    w = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL
        if vertical
        else Gtk.Orientation.HORIZONTAL,
        spacing=spacing,
    )
    if style:
        w.add_css_class(style)
    return w


def label(text, style=None, expand=False):
    l = Gtk.Label(label=text, xalign=0, wrap=True, hexpand=expand)
    if style:
        l.add_css_class(style)
    return l


def button(text, fn, primary=False):
    w = Gtk.Button(label=text)
    if primary:
        w.add_css_class("primary")
    w.connect("clicked", lambda *_: fn())
    return w


def row(parent, *widgets):
    r = box()
    for w in widgets:
        r.append(w)
    parent.append(r)
    return r


def dropdown(items, default):
    w = Gtk.DropDown.new_from_strings(items)
    w.set_selected(items.index(default) if default in items else 0)
    return w


def selected(w):
    return w.get_selected_item().get_string()


def spin(val, low, high, step=1):
    w = Gtk.SpinButton.new_with_range(low, high, step)
    w.set_value(val)
    return w


def slider(parent, title, val, lo, hi, step=1, suffix="", digits=0):
    w = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
    w.set_round_digits(digits)
    w.set_value(val)
    w.set_hexpand(True)
    l = label(title)
    l.set_size_request(155, -1)
    reading = label("", "val")
    reading.set_width_chars(7)
    reading.set_xalign(1)

    def update(*_):
        reading.set_text(f"{w.get_value():.{digits}f}" + suffix)

    update()
    w.connect("value-changed", update)
    row(parent, l, w, reading)
    return w


def switch(parent, title, value):
    w = Gtk.Switch(active=value, valign=Gtk.Align.CENTER)
    row(parent, label(title, expand=True), w)
    return w


def clear(parent):
    while child := parent.get_first_child():
        parent.remove(child)


class Devices(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id="org.colorshell.Devices",
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self.window = None
        self.busy = False
        self.pending = None
        self.screen = None
        self.live = None
        self.ddc = None

    def do_command_line(self, cmd):
        args = cmd.get_arguments()
        self.activate()
        if not self.busy:
            self.open(args[1] if len(args) > 1 and args[1] in PAGES else "mouse")
        return 0

    def do_activate(self):
        if self.window:
            self.window.present()
            return
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
        win = self.window = Gtk.ApplicationWindow(
            application=self, title="Устройства · ColorShell"
        )
        win.set_default_size(876, 692)
        win.set_titlebar(Gtk.HeaderBar())
        win.connect("close-request", self.close)
        body = box(spacing=0)
        win.set_child(body)
        self.nav = box(True, 6, "sidebar")
        self.nav.set_size_request(182, -1)
        body.append(self.nav)
        self.buttons = {}
        for key, (title, icon) in PAGES.items():
            if key in ("mouse", "display"):
                cap = label("УКАЗАТЕЛЬ" if key == "mouse" else "ИЗОБРАЖЕНИЕ", "caption")
                cap.set_margin_start(10)
                cap.set_margin_top(12)
                cap.set_margin_bottom(6)
                self.nav.append(cap)
            b = button("", lambda key=key: self.open(key))
            content = box()
            content.append(Gtk.Image(icon_name=icon))
            content.append(label(title))
            b.set_child(content)
            self.buttons[key] = b
            self.nav.append(b)
        spacer = box()
        spacer.set_vexpand(True)
        self.nav.append(spacer)
        self.nav.append(label("ColorShell  ·  Hyprland", "sub"))
        main = box(True, 0)
        body.append(main)
        self.scroll = Gtk.ScrolledWindow(
            hexpand=True, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER
        )
        main.append(self.scroll)
        self.panel = box(True, 14, "panel")
        self.scroll.set_child(self.panel)
        self.footer = box(style="footer")
        main.append(self.footer)
        self.status = label("", "sub", True)
        self.status.set_max_width_chars(42)
        self.footer.append(self.status)
        self.cancel = button("Отменить", self.cancel_changes)
        self.commit = button("Применить", self.submit, True)
        self.footer.append(self.cancel)
        self.footer.append(self.commit)
        win.present()

    def cancel_changes(self):
        if self.pending:
            self.finish(False)
        elif self.live:
            self.open(self.page)
        elif self.ddc:
            self.lock(True)

            def restored():
                self.lock(False)
                self.open("hardware")

            self.ddc.change(self.ddc.original.copy(), restored)

    def stop_live(self):
        if self.live:
            self.live.finish()
            self.live = None
        if self.ddc:
            self.ddc.closed = True
            self.ddc = None

    def close(self, *_):
        if self.busy and not self.pending:
            return True
        self.stop_live()
        if self.pending:
            self.finish(False)
        return self.busy

    def lock(self, value):
        self.busy = value
        self.nav.set_sensitive(not value)
        self.panel.set_sensitive(not value)
        self.commit.set_sensitive(not value)

    def report(self, err):
        self.status.set_text(str(err)[:160])
        print(err, file=sys.stderr)

    def task(self, fn, done):
        self.lock(True)
        self.status.set_text("Выполняется…")

        def complete(result, err):
            self.lock(False)
            if err:
                self.report(err)
            else:
                self.status.set_text("")
                done(result)
            return False

        def worker():
            try:
                result = fn()
            except Exception as e:
                GLib.idle_add(complete, None, e)
            else:
                GLib.idle_add(complete, result, None)

        threading.Thread(target=worker, daemon=True).start()

    def card(self, title):
        c = box(True, 10, "card")
        c.append(label(title, "caption"))
        self.panel.append(c)
        return c

    def open(self, key):
        self.stop_live()
        self.cancel.set_label("Отменить")
        self.commit.set_sensitive(True)
        self.page = key
        self.action = None
        self.cancel.set_visible(False)
        self.commit.set_visible(True)
        self.commit.set_label("Применить")
        self.status.set_text("")
        for k, b in self.buttons.items():
            if k == key:
                b.add_css_class("active")
            else:
                b.remove_css_class("active")
        clear(self.panel)
        self.scroll.get_vadjustment().set_value(0)
        try:
            if key in ("display", "color", "hardware"):
                self.screens = hw.monitors()
                names = [m["name"] for m in self.screens]
                if self.screen not in names:
                    self.screen = next(
                        (m["name"] for m in self.screens if m["focused"]), names[0]
                    )
                self.idx = names.index(self.screen)
                self.m = self.screens[self.idx]
                options = [m["model"] + "  ·  " + m["name"] for m in self.screens]
                select = dropdown(options, options[self.idx])

                def change(w, *_):
                    self.screen = names[w.get_selected()]
                    self.open(key)

                select.connect("notify::selected", change)
                row(self.panel, label(PAGES[key][0], "heading", True), select)
            else:
                self.panel.append(label(PAGES[key][0], "heading"))
            getattr(self, key)()
        except Exception as e:
            self.report(e)
            self.commit.set_visible(False)

    def submit(self):
        try:
            if self.pending:
                self.finish(True)
            elif self.action:
                self.action()
        except Exception as e:
            self.report(e)

    def preview(self, code, restore, save, check=None):
        proc = hw.watchdog(restore)
        try:
            hw.apply(code)
        except Exception:
            proc.stdin.close()
            proc.wait(timeout=7)
            raise
        self.pending = (proc, save)
        self.lock(True)
        self.cancel.set_visible(True)
        self.commit.set_label("Сохранить")
        self.commit.set_sensitive(False)
        self.deadline = deadline = time.monotonic() + 15

        def tick():
            if not self.pending or self.pending[0] != proc:
                return False
            left = deadline - time.monotonic()
            if left <= 0 or proc.poll() is not None:
                self.finish(False)
                return False
            self.status.set_text(f"Возврат прежних настроек через {int(left) + 1} с")
            if left < 14 and not self.commit.get_sensitive():
                try:
                    if check:
                        check()
                    errors = hw.run("hyprctl", "configerrors")
                    if errors:
                        raise ValueError(errors)
                except Exception as e:
                    if self.page == "display" and left > 12:
                        self.status.set_text("Проверяю режим монитора…")
                        return True
                    self.finish(False, preserve=self.page == "display")
                    self.report(e)
                    return False
                self.commit.set_sensitive(True)
            return True

        tick()
        GLib.timeout_add(250, tick)

    def finish(self, keep, preserve=False):
        proc, save = self.pending
        self.pending = None
        try:
            if keep and proc.poll() is None and time.monotonic() < self.deadline:
                save()
                proc.stdin.write(b"1")
            else:
                keep = False
        finally:
            proc.stdin.close()
            if proc.wait(timeout=7) != 0:
                hw.run("hyprctl", "reload")
            self.lock(False)
            self.cancel.set_visible(False)
            self.commit.set_label("Применить")
        if not preserve:
            self.open(self.page)
        self.status.set_text("Сохранено" if keep else "Восстановлены прежние настройки")

    def mouse(self):
        names = []
        fury = False
        for dev in hw.Path("/sys/class/input").glob("mouse*/device"):
            name = (dev / "name").read_text().strip()
            if (
                (dev / "id/vendor").read_text().strip(),
                (dev / "id/product").read_text().strip(),
            ) == ("04d9", "a09f") and name == "E-Signal USB Gaming Mouse":
                name = "ARDOR GAMING Fury  ·  PixArt PMW3327"
                fury = True
            names.append(name)
        self.panel.append(label("  ·  ".join(names) or "Системный указатель", "sub"))
        c = self.card("Движение")
        old = {}
        values = {}

        def get(k):
            old[k] = hw.option(k)
            return old[k]

        profiles = ["Адаптивное", "Без ускорения", "Пересчёт DPI"]
        ids = ["adaptive", "flat", "custom"]
        acc = get("input:accel_profile")
        profile = dropdown(
            profiles,
            profiles[ids.index(acc.split(" ")[0])]
            if acc.split(" ")[0] in ids
            else profiles[0],
        )
        row(c, label("Ускорение", expand=True), profile)
        speed = slider(
            c, "Чувствительность", get("input:sensitivity"), -1, 1, 0.01, "", 2
        )
        dpi = box(True)
        c.append(dpi)
        prefs = hw.load("dpi.json", [800, 800])
        base = spin(prefs[0], 50, 64000, 50)
        goal = spin(prefs[1], 50, 64000, 50)
        row(
            dpi,
            label("DPI сенсора", expand=True),
            base,
            label("Целевой DPI", expand=True),
            goal,
        )
        note = label("", "sub")
        dpi.append(note)

        def update(*_):
            custom = profile.get_selected() == 2
            dpi.set_visible(custom)
            speed.get_parent().set_visible(not custom)
            ratio = goal.get_value() / base.get_value()
            note.set_text(
                f"Множитель ×{ratio:.2f} для рабочего стола. Укажите DPI, выбранный на мыши. Сенсор и игры с прямым вводом не меняются."
            )

        for w in (goal, base):
            w.connect("value-changed", update)
        profile.connect("notify::selected", update)
        update()
        if fury:
            guide = self.card("Fury  ·  DPI и подсветка")
            guide.append(
                label(
                    "На корпусе кнопка 9 переключает DPI, кнопка 10 меняет эффект RGB. Для пересчёта чувствительности выберите цвет индикатора после переключения DPI.",
                    "sub",
                )
            )
            presets = box(False, 5)
            guide.append(presets)

            def choose(value):
                profile.set_selected(2)
                base.set_value(value)

            for value, color in [
                (400, "#ff5962"),
                (800, "#59de79"),
                (1200, "#507eff"),
                (2400, "#c579ff"),
                (3200, "#43ddff"),
                (6400, "#ffffff"),
            ]:
                w = button("", lambda v=value: choose(v))
                content = box(False, 5)
                dot = label("")
                dot.set_markup(f'<span foreground="{color}">●</span>')
                content.append(dot)
                content.append(label(str(value)))
                w.set_child(content)
                w.set_hexpand(True)
                presets.append(w)
            guide.append(
                label(
                    "Если заводские значения изменены, укажите свой DPI вручную. Запись настроек в память мыши недоступна.",
                    "sub",
                )
            )
        else:
            c.append(label("Цвет указателя можно выбрать в разделе «Курсор».", "sub"))
        c = self.card("Колесо и кнопки")
        k = "input:scroll_factor"
        values[k] = slider(
            c, "Скорость прокрутки", get(k), 0.1, 5, 0.05, "×", 2
        ).get_value
        for k, title in [
            ("input:natural_scroll", "Обратная прокрутка"),
            ("input:left_handed", "Поменять левую и правую кнопки местами"),
        ]:
            values[k] = switch(c, title, get(k)).get_active
        gtk = Gio.Settings.new("org.gnome.desktop.peripherals.mouse")
        c = self.card("Приложения GTK")
        click = slider(
            c, "Двойной клик", gtk.get_int("double-click"), 100, 1000, 10, " мс"
        )
        drag = slider(
            c, "Перетаскивание", gtk.get_int("drag-threshold"), 1, 32, 1, " px"
        )
        c = self.card("Фокус окон")
        k = "input:follow_mouse"
        choices = [
            "Только по клику",
            "Следует за мышью",
            "Без смены фокуса",
            "Независимый фокус",
        ]
        focus = dropdown(choices, choices[get(k)])
        row(c, label("При наведении", expand=True), focus)
        values[k] = focus.get_selected
        k = "input:follow_mouse_threshold"
        values[k] = slider(c, "Порог движения", get(k), 0, 100, 1, " px").get_value
        k = "cursor:no_warps"
        values[k] = switch(
            c, "Не перемещать курсор при смене фокуса", get(k)
        ).get_active

        def submit():
            updated = {k: read() for k, read in values.items()}
            a = ids[profile.get_selected()]
            if a == "custom":
                ratio = goal.get_value() / base.get_value()
                if not 0.1 <= ratio <= 8:
                    raise ValueError("Выберите множитель от 0,1 до 8")
                a = f"custom 1 0 {ratio:.6f} {2 * ratio:.6f}"
            updated.update(
                {
                    "input:sensitivity": 0
                    if a.startswith("custom")
                    else speed.get_value(),
                    "input:accel_profile": a,
                }
            )
            code = hw.pointer_code(updated)

            def persist():
                gtk.set_int("double-click", round(click.get_value()))
                gtk.set_int("drag-threshold", round(drag.get_value()))
                hw.save("pointer.lua", code)
                hw.save("dpi.json", [base.get_value_as_int(), goal.get_value_as_int()])

            restore = hw.pointer_code(old) if acc else "reload-pointer"
            self.preview(code, restore, persist)

        self.action = submit

    def cursor(self):
        if not (hw.HOME / ".local/bin/sync-cursor-theme").is_file():
            self.panel.append(label("Для настройки курсора установите модуль theme-sync.", "sub"))
            self.commit.set_visible(False)
            return
        key = hw.HOME / ".local/share/icons/Colorshell-Dynamic/.colorshell-sync-key"
        colors = (
            key.read_text().strip().split(":")
            if key.exists()
            else ["#D27FCE", "#C15C7D"]
        )
        prefs = hw.load("cursor.json", {})
        c = self.card("Цвет и размер")
        custom = switch(c, "Свой цвет вместо палитры обоев", prefs.get("custom", False))
        buttons = []
        for title, color in zip(("Основной цвет", "Акцент"), colors):
            rgba = Gdk.RGBA()
            rgba.parse(color)
            w = Gtk.ColorDialogButton(
                dialog=Gtk.ColorDialog(with_alpha=False), rgba=rgba
            )
            row(c, label(title, expand=True), w)
            buttons.append(w)
            custom.bind_property(
                "active", w, "sensitive", GObject.BindingFlags.SYNC_CREATE
            )
        size = slider(c, "Размер", prefs.get("size", 24), 16, 64, 1, " px")
        c.append(
            label(
                "Тема Bibata Modern применяется к Hyprland и приложениям GTK. Некоторые приложения подхватят тему при следующем запуске.",
                "sub",
            )
        )
        c = self.card("Видимость")
        hide = switch(
            c, "Скрывать при наборе текста", hw.option("cursor:hide_on_key_press")
        )
        delay = slider(
            c, "Скрыть после", hw.option("cursor:inactive_timeout"), 0, 60, 1, " с"
        )
        c.append(label("0 с — всегда показывать при бездействии.", "sub"))

        def submit():
            def color(w):
                v = w.get_rgba()
                return "#%02X%02X%02X" % tuple(
                    round(x * 255) for x in (v.red, v.green, v.blue)
                )

            settings = {
                "custom": custom.get_active(),
                "size": int(size.get_value()),
                "body": color(buttons[0]),
                "accent": color(buttons[1]),
            }
            code = hw.pointer_code(
                {
                    "cursor:hide_on_key_press": hide.get_active(),
                    "cursor:inactive_timeout": delay.get_value(),
                }
            )

            def work():
                hw.set_cursor(settings)
                hw.apply(code)
                hw.save("cursor.lua", code)

            self.task(work, lambda _: self.status.set_text("Курсор обновлён"))

        self.action = submit

    def display(self):
        m = self.m
        rules = [hw.monitor_rule(s) for s in self.screens]
        c = self.card("Режим экрана")
        modes = {}
        for raw in dict.fromkeys([*m["availableModes"], hw.current_mode(m)]):
            res, hz = raw.removesuffix("Hz").split("@")
            modes.setdefault(res, []).append(hz)
        res, hz = hw.current_mode(m).removesuffix("Hz").split("@")
        resolution = dropdown(list(modes), res)
        freq = dropdown(modes[res], hz)

        def rates(*_):
            items = modes[selected(resolution)]
            freq.set_model(Gtk.StringList.new(items))
            freq.set_selected(0)

        resolution.connect("notify::selected", rates)
        row(c, label("Разрешение", expand=True), resolution, label("Гц"), freq)
        is_custom = "timing" in rules[self.idx]
        manual = switch(c, "Свой режим · принудительная частота", is_custom)
        w0, h0 = map(int, res.split("x"))
        mw, mh, rate = spin(w0, 640, 4096, 8), spin(h0, 480, 2160), spin(float(hz) if is_custom else 75, 50, 75, 0.01)
        rate.set_digits(2)
        manual_row = row(c, mw, label("×"), mh, label("Гц"), rate)
        note = label("", "sub")
        c.append(note)
        override = switch(c, "Протестировать за пределами строчной частоты", False)
        warning_row = override.get_parent()

        def manual_mode():
            return f"{mw.get_value_as_int()}x{mh.get_value_as_int()}@{rate.get_value():.2f}"

        def update_mode(*_):
            enabled = manual.get_active()
            resolution.set_sensitive(not enabled)
            freq.set_sensitive(not enabled)
            manual_row.set_visible(enabled)
            note.set_visible(enabled)
            override.set_active(False)
            try:
                info = hw.custom_modes.prepare(dict(output=m["name"], mode=manual_mode()), m)
            except ValueError as e:
                info = str(e)
            note.set_text(info)
            warning_row.set_visible(enabled and info.startswith("Вне спецификации"))
            diagram.queue_draw()

        def choose_preset(mode):
            res, hz = mode.removesuffix("Hz").split("@")
            manual.set_active(False)
            resolution.set_selected(list(modes).index(res))
            freq.set_selected(modes[res].index(hz))
            self.status.set_text(f"Выбрано {res} · {hz} Гц. Нажмите «Применить».")

        presets = [raw for raw in m["availableModes"]
                   if abs(float(raw.split("@")[1].removesuffix("Hz")) - 75) < 0.1]
        if presets:
            choices75 = dropdown(presets, next((v for v in presets if v.startswith("1152x864@")), presets[0]))
            row(c, label("Штатные 75 Гц", expand=True), choices75,
                button("Выбрать", lambda: choose_preset(selected(choices75))))
        scale = spin(m["scale"] * 100, 75, 300, 5)
        rotation = dropdown(
            [
                "0°",
                "90°",
                "180°",
                "270°",
                "Зеркально",
                "Зеркально 90°",
                "Зеркально 180°",
                "Зеркально 270°",
            ],
            "0°",
        )
        rotation.set_selected(m["transform"])
        row(c, label("Масштаб, %", expand=True), scale, label("Поворот"), rotation)
        depth = dropdown(["8 бит", "10 бит"], str(rules[self.idx]["bitdepth"]) + " бит")
        row(c, label("Глубина цвета", expand=True), depth)
        caps = m.get("hardwareDetails", {})
        vrr = switch(c, "Переменная частота обновления (VRR)", m["vrr"])
        vrr.set_sensitive(bool(caps.get("vrrCapable")))
        if not caps.get("vrrCapable"):
            c.append(label("Этот выход не сообщает о поддержке VRR.", "sub"))
        c = self.card("Расположение экранов")
        diagram = Gtk.DrawingArea(content_height=108)
        c.append(diagram)
        choices = ["Вручную", "Слева", "Справа", "Сверху", "Снизу"]
        layout = dropdown(choices, "Вручную")
        other = 1 - self.idx
        if len(rules) == 2:
            x, y, w, h = hw.rect(rules[self.idx])
            a, b, u, v = hw.rect(rules[other])
            if y == b and (x + w == a or a + u == x):
                layout.set_selected(1 if x < a else 2)
            elif x == a and (y + h == b or b + v == y):
                layout.set_selected(3 if y < b else 4)
            row(
                c,
                label("Относительно " + self.screens[other]["model"], expand=True),
                layout,
            )
        xpos = spin(m["x"], -32768, 32768)
        ypos = spin(m["y"], -32768, 32768)
        coords = row(
            c, label("Координаты", expand=True), label("X"), xpos, label("Y"), ypos
        )

        def arrange(*_):
            coords.set_visible(layout.get_selected() == 0)

        layout.connect("notify::selected", arrange)
        arrange()
        for i, s in enumerate(self.screens):
            t = f"{i + 1}   {s['model']}   ·   {s['name']}   ·   {hw.current_mode(s)}   ·   ({s['x']}, {s['y']})"
            c.append(label(t, "val" if i == self.idx else "sub"))
        self.status.set_text("Новый режим нужно подтвердить за 15 секунд")

        def proposed():
            updated = [r.copy() for r in rules]
            r = updated[self.idx]
            r.update(
                mode=manual_mode() if manual.get_active() else selected(resolution) + "@" + selected(freq),
                transform=rotation.get_selected(),
                scale=scale.get_value() / 100,
                bitdepth=8 + 2 * depth.get_selected(),
                vrr=int(vrr.get_active()),
                position=f"{xpos.get_value_as_int()}x{ypos.get_value_as_int()}",
            )
            pos = layout.get_selected()
            if r["mode"] != rules[self.idx]["mode"]:
                r.pop("timing", None)
            if pos:
                left, right = (
                    (r, updated[other]) if pos in (1, 3) else (updated[other], r)
                )
                _, _, w, h = hw.rect(left)
                left["position"] = "0x0"
                right["position"] = f"{w}x0" if pos <= 2 else f"0x{h}"
            return updated

        def draw(area, cr, width, height):
            boxes = list(map(hw.rect, proposed()))
            x0 = min(x for x, y, w, h in boxes)
            y0 = min(y for x, y, w, h in boxes)
            total_w = max(x + w for x, y, w, h in boxes) - x0
            total_h = max(y + h for x, y, w, h in boxes) - y0
            zoom = min((width - 8) / total_w, (height - 8) / total_h)
            for i, (x, y, w, h) in enumerate(boxes):
                x = (x - x0) * zoom + (width - total_w * zoom) / 2
                y = (y - y0) * zoom + (height - total_h * zoom) / 2
                w, h = w * zoom, h * zoom
                cr.rectangle(x + 2, y + 2, max(1, w - 4), max(1, h - 4))
                cr.set_source_rgb(
                    *((0.47, 0.24, 0.46) if i == self.idx else (0.23, 0.20, 0.28))
                )
                cr.fill_preserve()
                cr.set_source_rgb(
                    *((0.95, 0.69, 0.92) if i == self.idx else (0.56, 0.50, 0.61))
                )
                cr.set_line_width(1.5)
                cr.stroke()
                if min(w, h) > 24:
                    cr.set_font_size(min(21, h * 0.45))
                    text = str(i + 1)
                    ext = cr.text_extents(text)
                    cr.move_to(x + (w - ext.width) / 2, y + (h + ext.height) / 2)
                    cr.set_source_rgb(1, 0.95, 1)
                    cr.show_text(text)

        diagram.set_draw_func(draw)
        for field in (mw, mh, rate):
            field.connect("value-changed", update_mode)
        manual.connect("notify::active", update_mode)
        update_mode()
        for ctrl in (layout, resolution, rotation, scale, xpos, ypos):
            signal = (
                "value-changed"
                if isinstance(ctrl, Gtk.SpinButton)
                else "notify::selected"
            )
            ctrl.connect(signal, lambda *_: diagram.queue_draw())

        def submit():
            if [hw.monitor_rule(s) for s in hw.monitors()] != rules:
                raise ValueError("Список мониторов изменился. Откройте раздел заново.")
            if manual.get_active():
                for field in (mw, mh, rate):
                    field.update()
            updated = proposed()
            if manual.get_active():
                msg = hw.custom_modes.prepare(updated[self.idx], m)
                if msg.startswith("Вне спецификации") and not override.get_active():
                    raise ValueError("Подтвердите тест вне спецификации или уменьшите частоту.")
            hw.validate(updated)
            code = hw.layout_code(updated)
            self.preview(
                code,
                hw.layout_code(rules),
                lambda: (hw.check_layout(updated), hw.save("displays.lua", code)),
                lambda: hw.check_layout(updated),
            )

        # Only installations with the optional game43 helper can use these launch options.
        self.action = submit
        if not (hw.HOME / ".local/bin/game43").is_file():
            return
        game = self.card("Игры 4∶3 · Gamescope")
        game_res = dropdown(["1024x768", "1152x864", "1280x960", "1440x1080", "1600x1200"], "1280x960")
        scaling = dropdown(["Растянуть", "Чёрные полосы"], "Растянуть")
        row(game, label("В игре", expand=True), game_res, scaling)
        game.append(label("Скопируйте строку в параметры запуска игры в Steam. Разрешение рабочего стола не изменится.", "sub"))
        def copy_game(cs):
            size = selected(game_res)
            opt = "fit" if scaling.get_selected() else "stretch"
            command = f"{hw.HOME}/.local/bin/game43 {size} {opt} {m['name']} %command%"
            if cs:
                w, h = size.split("x")
                command += f" -fullscreen -w {w} -h {h}"
            Gdk.Display.get_default().get_clipboard().set(command)
            self.status.set_text("Параметры запуска скопированы")
        row(game, button("Скопировать для CS2", lambda: copy_game(True)),
            button("Для другой игры", lambda: copy_game(False)))

    def color(self):
        profiles = hw.load("color.json", {})
        p = profiles.get(self.screen, hw.COLOR)
        controls = {}
        sample = Gtk.DrawingArea(content_height=46)

        def bars(area, cr, width, height):
            for i in range(16):
                cr.set_source_rgb(*([i / 15] * 3))
                cr.rectangle(i * width / 16, 0, width / 16 + 1, 22)
                cr.fill()
            colors = [(1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1), (1, 0, 1)]
            for i, color in enumerate(colors):
                cr.set_source_rgb(*color)
                cr.rectangle(i * width / 6, 24, width / 6 + 1, 22)
                cr.fill()

        sample.set_draw_func(bars)
        self.panel.append(sample)
        c = self.card("Коррекция изображения")
        for key, title, lo, hi in [
            ("brightness", "Яркость", 30, 160),
            ("contrast", "Контраст", 40, 180),
            ("gamma", "Гамма", 50, 200),
            ("saturation", "Насыщенность", 0, 200),
            ("hue", "Оттенок", -180, 180),
        ]:
            controls[key] = slider(
                c, title, p[key], lo, hi, 1, "°" if key == "hue" else "%"
            )
        c = self.card("Баланс белого")
        for key, title in zip(
            ("red", "green", "blue"), ("Красный", "Зелёный", "Синий")
        ):
            controls[key] = slider(c, title, p[key], 20, 150, 1, "%")

        def preset(**settings):
            for k, v in (hw.COLOR | settings).items():
                controls[k].set_value(v)

        row(
            c,
            button("Тёплый", lambda: preset(green=91, blue=77)),
            button("Холодный", lambda: preset(red=85, green=94)),
            button("Яркие цвета", lambda: preset(saturation=125, contrast=108)),
            button("Сбросить", preset),
        )
        self.panel.append(
            label(
                "Программная коррекция только для выбранного экрана. Подсветка и параметры меню монитора меняются отдельно в DDC/CI.",
                "sub",
            )
        )

        live = self.live = ColorPreview(
            self.screens, self.screen, profiles, self.report
        )
        self.commit.set_label("Сохранить")
        self.commit.set_sensitive(False)
        self.status.set_text("Двигайте ползунки для предпросмотра")

        def changed(*_):
            if self.live is not live:
                return
            live.change({k: round(w.get_value()) for k, w in controls.items()})
            self.cancel.set_visible(True)
            self.commit.set_sensitive(True)
            self.status.set_text("Предпросмотр · при выходе изменения отменятся")

        for w in controls.values():
            w.connect("value-changed", changed)

        def submit():
            live.finish(True)
            self.live = None
            self.open("color")
            self.status.set_text("Цвет сохранён")

        self.action = submit

    def hardware(self):
        c = self.card("Настройки самого монитора")
        c.append(
            label(
                "Изменения записываются напрямую через DDC/CI и сохраняются в самом мониторе.",
                "sub",
            )
        )
        content = box(True, 10)
        c.append(content)
        self.commit.set_visible(False)
        name = self.screen

        def display(result):
            clear(content)
            bus, data = result
            controls = {}
            for code, (val, mx) in data.items():
                controls[code] = slider(content, hw.VCP[code], val, 0, mx)

            def error(e):
                self.lock(False)
                self.report(e)

            live = self.ddc = HardwarePreview(name, bus, data, error)
            self.cancel.set_label("Вернуть исходные")
            self.status.set_text("Настройки меняются сразу")

            def changed(*_):
                if self.ddc is not live:
                    return
                self.cancel.set_visible(True)
                self.status.set_text("Передаю настройки монитору…")
                live.change(
                    {k: round(w.get_value()) for k, w in controls.items()},
                    lambda: self.status.set_text("Настройки отправлены монитору"),
                )

            for w in controls.values():
                w.connect("value-changed", changed)

        self.panel.append(button("Обновить данные", lambda: self.open("hardware")))
        self.task(lambda: hw.ddc_read(name), display)


if __name__ == "__main__":
    sys.exit(Devices().run(sys.argv))
