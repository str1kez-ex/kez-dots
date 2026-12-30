function fish_user_key_bindings
    # Leave Ctrl+C and Backspace untouched outside the selected command.
    bind ctrl-a 'if test -n "$(commandline)"
        set -g fish_bind_mode selected
        commandline -f beginning-of-buffer begin-selection end-of-buffer
    end'
    bind -M selected ctrl-a end-selection beginning-of-buffer begin-selection end-of-buffer
    bind -M selected ctrl-c 'commandline -s | fish_clipboard_copy'
    for key in backspace delete
        bind -M selected $key -m default kill-selection end-selection
    end
    bind -M selected escape -m default end-selection
    for key in left home
        bind -M selected $key -m default end-selection beginning-of-buffer
    end
    for key in right end
        bind -M selected $key -m default end-selection end-of-buffer
    end
    bind -M selected up -m default end-selection up-or-search
    bind -M selected down -m default end-selection down-or-search
    bind -M selected ctrl-v -m default kill-selection end-selection fish_clipboard_paste
    bind -M selected enter -m default end-selection execute
    bind -M selected '' -m default begin-undo-group kill-selection end-selection self-insert end-undo-group
end
