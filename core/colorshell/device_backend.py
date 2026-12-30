"""ColorShell device controls. Hyprland loads confirmed settings on startup and reload."""

import custom_modes
import json
import os
import re
import select
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
STATE = Path(os.getenv("XDG_STATE_HOME") or HOME / ".local/state") / "colorshell"
STATE.mkdir(parents=True, exist_ok=True)


def run(*args, timeout=6):
    p = sp.run(
        list(map(str, args)),
        text=True,
        capture_output=True,
        check=False,
        timeout=timeout,
    )
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout or str(args[0])).strip()[:240])
    return p.stdout.strip()


def save(name, value):
    with tempfile.NamedTemporaryFile(dir=STATE, mode="w", delete=False) as f:
        f.write(
            value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        )
    os.replace(f.name, STATE / name)


def load(name, default):
    path = STATE / name
    return json.loads(path.read_text()) if path.exists() else default


def apply(code):
    result = run("hyprctl", "eval", code)
    if result != "ok":
        raise RuntimeError(result or "Hyprland не принял настройки")


def option(key):
    data = json.loads(run("hyprctl", "getoption", key, "-j"))
    val = next(data[k] for k in ("bool", "float", "int", "str") if k in data)
    return "" if val == "[[EMPTY]]" else val


def lua(fields):
    return (
        "{"
        + ",".join(
            k + "=" + json.dumps(v, ensure_ascii=False) for k, v in fields.items()
        )
        + "}"
    )


def pointer_code(values):
    parts = []
    for group in ("input", "cursor"):
        fields = {
            k.split(":")[1]: v for k, v in values.items() if k.startswith(group + ":")
        }
        if fields:
            parts.append(group + "=" + lua(fields))
    return "hl.config({" + ",".join(parts) + "})"


def set_cursor(settings):
    previous = load("cursor.json", {})
    save("cursor.json", settings)
    try:
        run(HOME / ".local/bin/sync-cursor-theme", timeout=90)
    except Exception:
        save("cursor.json", previous)
        raise


def monitors():
    return sorted(
        json.loads(run("hyprctl", "monitors", "-j")), key=lambda m: (m["x"], m["y"])
    )


def current_mode(m):
    return f"{m['width']}x{m['height']}@{m['refreshRate']:.2f}Hz"


def monitor_rule(m):
    return custom_modes.restore_timing({
        "output": m["name"],
        "mode": current_mode(m).removesuffix("Hz"),
        "position": f"{m['x']}x{m['y']}",
        "scale": m["scale"],
        "transform": m["transform"],
        "bitdepth": 10 if "2101010" in m["currentFormat"] else 8,
        "cm": m["colorManagementPreset"],
        "vrr": int(m["vrr"]),
    }, STATE / "displays.lua")


def layout_code(rules):
    return "do\n" + "\n".join(custom_modes.render(r, lua) for r in rules) + "\nend"


def rect(rule):
    w, h = map(int, rule["mode"].split("@")[0].split("x"))
    if rule["transform"] % 2:
        w, h = h, w
    x, y = map(int, rule["position"].split("x"))
    return x, y, round(w / rule["scale"]), round(h / rule["scale"])


def validate(rules):
    seen = []
    for r in rules:
        x, y, w, h = rect(r)
        for a, b, c, d in seen:
            if x < a + c and a < x + w and y < b + d and b < y + h:
                raise ValueError(
                    "Экраны перекрываются. Выберите автоматическое расположение."
                )
        seen.append((x, y, w, h))


def check_layout(rules):
    live = {m["name"]: monitor_rule(m) for m in monitors()}
    for rule in rules:
        actual = live.get(rule["output"])
        if not actual or any(
            actual[k] != rule[k] for k in ("position", "transform", "bitdepth")
        ):
            raise ValueError(
                "Система отклонила выбранное расположение или глубину цвета"
            )
        mode, hz = rule["mode"].split("@")
        got, freq = actual["mode"].split("@")
        if (
            mode != got
            or abs(float(hz) - float(freq)) > 0.02
            or abs(rule["scale"] - actual["scale"]) > 0.01
        ):
            raise ValueError(
                f"{rule['output']} · Запрошено {mode} @ {hz} Гц, "
                f"система выбрала {got} @ {freq} Гц. "
                "Режим или масштаб отклонён. Изменения отменены."
            )


def watchdog(restore, live=False):
    return sp.Popen(
        [sys.executable, __file__, "--rollback", restore, "live" if live else "timed"],
        stdin=sp.PIPE,
        start_new_session=True,
    )


def guard(restore, pipe, timeout=18):
    if select.select([pipe], [], [], timeout)[0] and pipe.read(1) == b"1":
        return
    if restore == "reload-pointer":
        run("hyprctl", "reload", "config-only")
    else:
        apply(restore)


COLOR = {
    "brightness": 100,
    "contrast": 100,
    "gamma": 100,
    "saturation": 100,
    "hue": 0,
    "red": 100,
    "green": 100,
    "blue": 100,
}


def shader(profiles, screens):
    src = """#version 300 es
precision highp float;
uniform sampler2D tex;
uniform int wl_output;
in vec2 v_texcoord;
out vec4 fragColor;
void main(){
    vec4 pixel=texture(tex,v_texcoord);
    vec3 c=pixel.rgb;
"""
    for m in screens:
        p = profiles.get(m["name"], COLOR)
        if p == COLOR:
            continue
        rgb = ",".join(str(p[k] / 100) for k in ("red", "green", "blue"))
        src += f"""
    if(wl_output == {int(m["id"])}){{
        c=(c-0.5)*{p["contrast"] / 100}+0.5;
        float a=radians({float(p["hue"])});
        vec3 axis=normalize(vec3(1.0));
        c=c*cos(a)+cross(axis,c)*sin(a)+axis*dot(axis,c)*(1.0-cos(a));
        c=mix(vec3(dot(c,vec3(0.2126,0.7152,0.0722))),c,{p["saturation"] / 100});
        c=pow(max(c,vec3(0.0)),vec3({100 / p["gamma"]}));
        c*=vec3({rgb})*{p["brightness"] / 100};
    }}
"""
    return src + "    fragColor=vec4(clamp(c,0.0,1.0),pixel.a);\n}\n"


def shader_code(path):
    return "hl.config({decoration=" + lua({"screen_shader": str(path)}) + "})"


def prepare_color(profiles):
    old = option("decoration:screen_shader")
    paths = [STATE / f"display-{i}.frag" for i in range(2)]
    if old and Path(old) not in paths:
        raise ValueError(
            "Сейчас работает другой экранный шейдер. Сначала отключите его."
        )
    path = ""
    if any(v != COLOR for v in profiles.values()):
        path = paths[int(old == str(paths[0]))]
        save(path.name, shader(profiles, monitors()))
        run("glslangValidator", path)
    return shader_code(path), shader_code(old)


VCP = {
    "10": "Яркость",
    "12": "Контраст",
    "16": "Красный",
    "18": "Зелёный",
    "1A": "Синий",
}


def ddc_bus(name):
    if not shutil.which("ddcutil"):
        raise ValueError(
            "Пакет ddcutil не установлен. Установите ddcutil для аппаратных настроек монитора; программная коррекция доступна в разделе «Цвет»."
        )
    for block in run("ddcutil", "detect", "--brief", timeout=15).split("\n\n"):
        if block.startswith("Display ") and re.search(
            r"card\d+-" + re.escape(name) + r"\s", block
        ):
            return re.search(r"/dev/i2c-(\d+)", block)[1]
    raise ValueError(
        "Нет связи по DDC/CI. Проверьте меню монитора и кабель. Программная коррекция доступна в разделе «Цвет»."
    )


def ddc_read(name):
    bus = ddc_bus(name)
    result = run("ddcutil", "--bus", bus, "getvcp", *VCP, "--terse", timeout=15)
    values = {
        code: (int(v), int(mx))
        for code, v, mx in re.findall(r"VCP (\w+) C (\d+) (\d+)", result)
    }
    if not values:
        raise ValueError("Монитор не сообщил поддерживаемые параметры")
    return bus, values


def ddc_write(name, bus, changes):
    if ddc_bus(name) != bus:
        raise ValueError("Подключение изменилось. Обновите список устройств.")
    for code, value in changes.items():
        run("ddcutil", "--bus", bus, "setvcp", code, value, timeout=12)
    return ddc_read(name)


if __name__ == "__main__" and sys.argv[1:] and sys.argv[1] == "--rollback":
    guard(sys.argv[2], sys.stdin.buffer, None if sys.argv[3:] == ["live"] else 18)

# Rebind the saved profiles when the compositor assigns new output IDs.
if __name__ == "__main__" and sys.argv[1:] == ["--sync-color"]:
    profiles = load("color.json", {})
    if profiles and any(p != COLOR for p in profiles.values()):
        old = option("decoration:screen_shader")
        if old and Path(old) in [STATE / f"display-{i}.frag" for i in range(2)]:
            if Path(old).read_text() != shader(profiles, monitors()):
                code, _ = prepare_color(profiles)
                apply(code)
                save("color.lua", code)
