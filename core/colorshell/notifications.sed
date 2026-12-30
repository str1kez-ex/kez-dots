# An unplugged or unknown output falls back to the focused monitor.
/^  static forFocusedMonitor(create) {/,/^  }$/ {
  s/forFocusedMonitor(create)/forFocusedMonitor(create, connector)/
  s/const focusedMonitor = compositor_default2.getDefault().focusedMonitor;/const compositor = compositor_default2.getDefault();\n      const preferred = connector \&\& compositor.monitors.find(m => m.name === connector \&\& m.getGMonitor());\n      const focusedMonitor = preferred || compositor.focusedMonitor;/
}
/^var FloatingNotifications = /,/^});$/ {
  s/^});$/}, GLib.getenv("COLORSHELL_NOTIFICATION_MONITOR"));/
}
# Respect DND, replacements and the application's silent flag.
/^    this.emit("notification-added", notif);/a\
    if (GLib.getenv("COLORSHELL_NOTIFICATION_SOUND") === "1" && !replaced && !notif.get_suppress_sound()) {\
      const sink = GLib.getenv("COLORSHELL_NOTIFICATION_SINK");\
      try {\
        Gio.Subprocess.new([\
          "/usr/bin/paplay", "--client-name=ColorShell Notifications",\
          ...(sink ? ["--device=" + sink] : []),\
          "--property=media.role=event", "--volume=36045",\
          "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga"\
        ], Gio.SubprocessFlags.NONE);\
      } catch (error) { console.warn(error.message); }\
    }
