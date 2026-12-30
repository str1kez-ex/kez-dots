"""Generate reduced-blanking DRM timings and retain them across layout changes."""
import json
import math
from pathlib import Path

def timing(width, height, hz):
    if not (640 <= width <= 4096 and 480 <= height <= 2160 and 50 <= hz <= 75):
        raise ValueError("Укажите 640–4096 × 480–2160 и 50–75 Гц.")
    if width % 8:
        raise ValueError("Ширина должна быть кратна 8.")
    ht = width + 80
    blank = max(15, math.ceil(height * 0.000460 * hz / (1 - 0.000460 * hz)))
    vt = height + blank
    clock = math.floor(ht * vt * hz / 1000) / 1000
    return (f"modeline {clock:.3f} {width} {width+8} {width+40} {ht} "
            f"{height} {vt-14} {vt-6} {vt} +hsync -vsync", clock, vt * hz / 1000)

def limits(output):
    for path in Path("/sys/class/drm").glob("card*-" + output + "/edid"):
        data = path.read_bytes()
        for i in range(54, 126, 18):
            if data[i:i+5] == b"\0\0\0\xfd\0":
                return (*data[i+5:i+9], data[i+9]*10)
    return None

def prepare(rule, monitor):
    mode = rule["mode"]
    res, rate = mode.split("@")
    # Resolve nominal 75 Hz to e.g. 75.03 Hz before requesting custom timings.
    rates = [raw.removesuffix("Hz").split("@")[1] for raw in monitor["availableModes"]
             if raw.startswith(res + "@")]
    nearest = min(rates, key=lambda x: abs(float(x)-float(rate)), default=None)
    if nearest and abs(float(nearest)-float(rate)) <= 0.05:
        rule["mode"] = res + "@" + nearest
        rule.pop("timing", None)
        return f"Штатный режим · {res} · {nearest} Гц"
    w, h = map(int, res.split("x"))
    line, clock, khz = timing(w, h, float(rate))
    info = limits(rule["output"])
    if info:
        low, high, hmin, hmax, maxclock = info
        if not low <= float(rate) <= high or clock > maxclock or khz < hmin:
            raise ValueError(f"Вне диапазона монитора ({low}–{high} Гц, до {maxclock} МГц).")
        if khz > hmax:
            if khz > hmax * 1.05:
                raise ValueError(f"Превышен предел строчной частоты {hmax} кГц.")
            message = f"Вне спецификации! {khz:.2f} кГц при пределе {hmax} кГц. Экран может погаснуть."
        else:
            message = f"Нестандартный режим · {clock:.2f} МГц · {khz:.2f} кГц"
    else:
        raise ValueError("Не удалось прочитать пределы частот монитора.")
    rule["timing"] = line
    return message

def restore_timing(rule, path):
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith("-- custom "):
                name, mode, timing_line = json.loads(line[10:])
                if name == rule["output"] and mode == rule["mode"]:
                    rule["timing"] = timing_line
    return rule

def render(rule, lua):
    fields = rule.copy()
    prefix = ""
    if "timing" in fields:
        prefix = "-- custom " + json.dumps([fields["output"], fields["mode"], fields["timing"]]) + "\n"
        fields["mode"] = fields.pop("timing")
    return prefix + "hl.monitor(" + lua(fields) + ")"
