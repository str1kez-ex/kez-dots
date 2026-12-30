// QuickDeck row for the existing device settings app.
function localDeviceButtons() {
  function deviceButton(page, title, description, icon) {
    const launch = () => {
      const launcher = new Gio.SubprocessLauncher({ flags: Gio.SubprocessFlags.NONE });
      launcher.unsetenv("LD_PRELOAD");
      launcher.spawnv(["/usr/bin/python3", GLib.build_filenamev([
        GLib.get_user_config_dir(), "colorshell", "devices.py"
      ]), page]);
      window_default.getDefault().close("control-center");
    };
    return jsx(Gtk.Box, { class: "g-qtile", children: jsx(Gtk.Button, {
      class: "g-qtile-main", hexpand: true, onClicked: launch,
      children: jsxs(Gtk.Box, { spacing: 8, valign: Gtk.Align.CENTER, children: [
        jsx(Gtk.Image, { iconName: icon }),
        jsxs(Gtk.Box, { orientation: Gtk.Orientation.VERTICAL, hexpand: true, children: [
          jsx(Gtk.Label, { class: "g-qtile-title", xalign: 0, label: title }),
          jsx(Gtk.Label, { class: "g-qtile-sub", xalign: 0, label: description })
        ] }),
        jsx(Gtk.Image, { iconName: "go-next-symbolic" })
      ] })
    }) });
  }
  return jsxs(Gtk.Box, { spacing: 6, homogeneous: true, hexpand: true, children: [
    deviceButton("mouse", "Мышь", "Курсор и DPI", "input-mouse-symbolic"),
    deviceButton("display", "Мониторы", "Экран и цвет", "video-display-symbolic")
  ] });
}
