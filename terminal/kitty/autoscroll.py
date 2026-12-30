"""Middle-click scrolling for Kitty history and mouse-aware TUIs."""
from math import exp
from time import monotonic

from kittens.tui.handler import result_handler
from kitty.fast_data_types import GLFW_MOUSE_BUTTON_MIDDLE, PRESS, add_timer, send_mouse_event


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    w = boss.window_id_map.get(target_window_id)
    if not w:
        return
    previous = getattr(w, '_middle_scroll_stop', None)
    if previous:
        previous()
        return
    if args[1] == 'stop':
        return

    anchor = w.current_mouse_position()
    s = w.screen
    main_buffer = s.is_main_linebuf()
    app = args[1] == 'app'
    if not anchor or (not app and not main_buffer):
        return

    def stop():
        if getattr(w, '_middle_scroll_stop', None) is not stop:
            return
        w._middle_scroll_stop = None
        w.set_user_var('middle_scroll', None)
        if s.current_pointer_shape() == 'ns-resize':
            s.change_pointer_shape('<', '')
        if not app and s.is_main_linebuf():
            s.scroll_to_absolute(s.scrolled_by)

    w.finish_scroll_animation()
    position = last_line = s.scrolled_by
    direction = speed = phase = 0
    last = monotonic()
    w._middle_scroll_stop = stop
    w.set_user_var('middle_scroll', '1')
    s.change_pointer_shape('>', 'ns-resize')

    def tick(timer):
        nonlocal last, direction, speed, phase, position, last_line
        if boss.window_id_map.get(target_window_id) is not w or w._middle_scroll_stop is not stop:
            return
        mouse = w.current_mouse_position()
        if (not mouse or not w.is_focused or boss.active_window is not w
                or w.current_mouse_event_button != GLFW_MOUSE_BUTTON_MIDDLE
                or s.is_main_linebuf() != main_buffer):
            stop()
            return

        now = monotonic()
        # Drop elapsed time after stalls instead of jumping to catch up.
        dt, last = min(now - last, 0.022), now
        dy = mouse['cell_y'] - anchor['cell_y']
        distance = max(0, abs(dy) - 1)
        if not distance:
            direction = speed = phase = 0
            add_timer(tick, 1 / 60, False)
            return

        sign = 1 if dy > 0 else -1
        if app:
            target = min(72, 3 + 1.6 * distance + 0.09 * distance ** 2)
        else:
            target = min(240, 4 + 1.15 * distance ** 1.7)
        if direction != sign:
            # Respond immediately on start or reversal, without leftover motion.
            direction, speed, phase = sign, target, 1.0
            dt = 0
        else:
            speed += (target - speed) * (1 - exp(-dt / 0.045))

        if app:
            # Codex moves by whole rows. Schedule the next notch at its own
            # deadline, never sending a batch of wheel events in one frame.
            phase += dt * speed
            if phase >= 1:
                if not send_mouse_event(s, anchor['cell_x'], anchor['cell_y'],
                                        4 if dy < 0 else 5, PRESS, 0):
                    stop()
                    return
                phase = min(phase - 1, 0.15)
            delay = max(0.001, min(1 / 60, (1 - phase) / speed))
        else:
            # Sub-line positions allow Kitty to move by pixels between rows.
            position += s.scrolled_by - last_line
            position = max(0, min(s.historybuf.count, position - direction * dt * speed))
            s.scroll_to_absolute(position)
            last_line = s.scrolled_by
            delay = 1 / 144
        add_timer(tick, delay, False)

    add_timer(tick, 1 / 120, False)
