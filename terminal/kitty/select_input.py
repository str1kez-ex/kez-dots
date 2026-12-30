"""Kitty shortcut for the draft in Codex CLI. Leave other TUIs alone."""
import os

from kittens.tui.handler import result_handler
from kitty.clipboard import set_clipboard_string
from kitty.fast_data_types import EXTEND_CELL, add_timer


def main(args):
    pass


def foreground(w):
    # Do not intercept keys in a child editor, SSH session, or running job.
    processes = w.child.foreground_processes
    if len(processes) == 1:
        pid = processes[0]['pid']
        try:
            return pid, os.path.basename(os.readlink(f"/proc/{pid}/exe"))
        except OSError:
            pass
    return None, None


def has_draft_editor(pid):
    try:
        with open(f'/proc/{pid}/environ', 'rb') as f:
            return b'VISUAL=' + os.fsencode(os.path.expanduser('~/.config/kitty/codex-draft')) in f.read().split(b'\0')
    except OSError:
        return False


def in_region(s):
    x, y = s.cursor.x, s.cursor.y
    if not x and y:
        x, y = s.columns, y-1
    return x and s.line(y).cursor_from(x-1).reverse


def draft(s):
    # The draft is the highlighted block surrounding the cursor, with a
    # bold chevron and a blank padding row above and below. Skip history.
    if s.scrolled_by or not s.cursor_visible or s.cursor.x < 2:
        return
    y = s.cursor.y
    bg = s.line(y).cursor_from(0).bg
    if not bg:
        return
    top = bottom = y
    while top > 0 and s.line(top-1).cursor_from(0).bg == bg:
        top -= 1
    while bottom+1 < s.lines and s.line(bottom+1).cursor_from(0).bg == bg:
        bottom += 1
    first, last = top+1, bottom-1
    if not first <= y <= last:
        return
    line = s.line(first)
    if line[0] != '›' or not line.cursor_from(0).bold or line.cursor_from(0).dim:
        return
    if line.cursor_from(2).dim and first == last and s.cursor.x == 2:
        return
    rows = [str(s.line(i))[2:].rstrip() for i in range(first, last+1)]
    if not any(rows):
        return
    end = s.columns-1
    while end > 2 and s.line(last)[end] in (' ', '\0'):
        end -= 1
    return first, last, end, '\n'.join(rows)


def reset(w):
    w.set_user_var('draft_selected', None)
    w._draft_selection = None


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    w = boss.window_id_map.get(target_window_id)
    if not w:
        return
    key = args[1]
    pid, program = foreground(w)
    s = w.screen
    if key == 'ctrl+a' and program != 'codex':
        w.send_key(key)
        return
    if key in ('ctrl+c', 'backspace') and 'prompt_selection' in w.user_vars:
        w.set_user_var('prompt_selection', None)
        if program in ('bash', 'zsh') and not w.has_selection() and in_region(s):
            w.write_to_child(b'\x1b[883~' if key == 'ctrl+c' else b'\x1b[884~')
            return
    info = draft(s) if program == 'codex' else None
    if key == 'ctrl+a':
        if not info:
            return
        first, last, end, text = info
        # Wrapped text and scroll indicators cannot be copied losslessly
        # from a terminal grid. Ask Codex for its real draft when available.
        if (first != last or end >= s.columns-2) and has_draft_editor(pid):
            w.send_key('ctrl+g')
            return
        s.start_selection(2, first, False, EXTEND_CELL, True)
        s.update_selection(end, last, False, True)
        w.set_user_var('draft_selected', '1')
        token = (pid, info, s.cursor.x, s.cursor.y, w.text_for_selection())
        w._draft_selection = token

        def watch(timer):
            if boss.window_id_map.get(target_window_id) is not w or w._draft_selection is not token:
                return
            if (s.cursor.x, s.cursor.y, w.text_for_selection()) != token[2:]:
                if w.text_for_selection() == token[-1]:
                    s.clear_selection()
                reset(w)
                return
            add_timer(watch, 0.15, False)

        add_timer(watch, 0.15, False)
        return
    if not info or getattr(w, '_draft_selection', None) != (
            pid, info, s.cursor.x, s.cursor.y, w.text_for_selection()):
        reset(w)
        if key == 'ctrl+c':
            w.copy_and_clear_or_interrupt()
        else:
            w.send_key(key)
        return
    first, last, end, text = info
    if key == 'ctrl+c':
        set_clipboard_string(text)
        return
    s.clear_selection()
    reset(w)
    if key == 'backspace':
        # Delete to both ends, including hard newlines. Never send an
        # interrupt to a running agent or simulate Enter.
        for chord in ('ctrl+u', 'ctrl+k'):
            for _ in range(2 * (last-first) + 1):
                w.send_key(chord)
