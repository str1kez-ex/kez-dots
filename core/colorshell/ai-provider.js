// Loaded by the Colorshell launcher after the bundled Codex tab is defined.
const SharedAiTab = AiTab;
const aiProviderStateDir = GLib25.build_filenamev([GLib25.get_user_state_dir(), "colorshell"]);
const aiProviderStatePath = GLib25.build_filenamev([aiProviderStateDir, "ai-provider"]);

function readAiProvider() {
  try {
    return readFile(aiProviderStatePath).trim() === "opencode" ? "opencode" : "codex";
  } catch {
    return "codex";
  }
}

const [aiProvider, setAiProvider] = createState(readAiProvider());

function selectAiProvider(provider) {
  if (aiProvider() === provider) return;
  setAiProvider(provider);
  try {
    GLib25.mkdir_with_parents(aiProviderStateDir, 0o700);
    GLib25.file_set_contents(aiProviderStatePath, `${provider}\n`);
  } catch (error) {
    console.error("Не удалось сохранить выбор ИИ", error);
  }
}

function findOpenCode() {
  const local = GLib25.build_filenamev([GLib25.get_home_dir(), ".local", "bin", "opencode"]);
  return GLib25.find_program_in_path("opencode") ||
    (GLib25.file_test(local, GLib25.FileTest.IS_EXECUTABLE) ? local : null);
}

function openAiTerminal(argv, path) {
  const terminal = generalConfig.getProperty("aliases.terminal", "string") || "kitty";
  const launcher = new Gio21.SubprocessLauncher({ flags: Gio21.SubprocessFlags.NONE });
  launcher.set_cwd(path && GLib25.file_test(path, GLib25.FileTest.IS_DIR) ? path : GLib25.get_home_dir());
  launcher.unsetenv("LD_PRELOAD");
  return launcher.spawnv([terminal, "-e", ...argv]);
}

async function readOpenCodeJson(argv) {
  const launcher = new Gio21.SubprocessLauncher({
    flags: Gio21.SubprocessFlags.STDOUT_PIPE | Gio21.SubprocessFlags.STDERR_SILENCE
  });
  launcher.unsetenv("LD_PRELOAD");
  launcher.set_cwd(GLib25.get_home_dir());
  const child = launcher.spawnv(argv);
  const [out] = await child.communicate_utf8_async(null, null);
  if (!child.get_successful()) throw Error("OpenCode завершился с ошибкой");
  return JSON.parse(out);
}

function createOpenCodeUsage() {
  let current = {
    chats: [], conversations: 0, requestsToday: 0, requestsTotal: 0,
    inputTokens: 0, outputTokens: 0, cacheReadTokens: 0, todayTokens: 0,
    lastUpdatedText: "—", topModel: "—", version: "—",
    quota: { groupName: "OpenCode Go", fetchedAtText: "—", loading: false }
  };
  const [binding, publish] = createState(current);
  let timer = 0, users = 0, reading = false, lastFetch = 0;
  function update(fields) {
    current = { ...current, ...fields };
    publish(current);
  }
  function bucket(raw) {
    if (!Number.isFinite(raw?.percent) || !(raw.resetsAt > Date.now())) return null;
    const resetUnix = Math.floor(raw.resetsAt / 1000);
    const remainingPercent = raw.limited ? 0 : Math.max(0, Math.min(100, 100 - raw.percent));
    return { resetUnix, remainingPercent, ...formatResetTiming(resetUnix, GLib25.DateTime.new_now_local()) };
  }
  let limits;
  function showLimits(error = null) {
    const fiveHour = bucket(limits?.rolling), weekly = bucket(limits?.weekly);
    update({ quota: {
      groupName: "OpenCode Go", loading: false, fiveHour, weekly,
      fetchedAtText: GLib25.DateTime.new_from_unix_local(Math.floor(lastFetch / 1000)).format("%d.%m %H:%M"),
      error: error || (!fiveHour && !weekly ? "Нет данных о лимитах OpenCode Go" : null)
    } });
  }
  async function refreshQuota() {
    if (current.quota.loading) return;
    update({ quota: { ...current.quota, loading: true } });
    try {
      const result = await readOpenCodeJson(["/usr/bin/timeout", "12", findOpenCode(),
        "api", "GET", "/api/experimental/usage/limits"]);
      lastFetch = Date.now();
      limits = result.data?.go;
      showLimits();
    } catch (error) {
      lastFetch = Date.now();
      limits = null;
      showLimits("Не удалось обновить лимиты OpenCode Go");

    }
  }
  async function refresh() {
    if (reading) return;
    if (Date.now() - lastFetch >= 60000) refreshQuota();
    else if (limits && !current.quota.loading) {
      showLimits();
    }
    reading = true;
    try {
      const script = GLib25.build_filenamev([GLib25.get_user_config_dir(), "colorshell", "opencode-history.py"]);
      const data = await readOpenCodeJson(["/usr/bin/python3", "-I", script]);
      update({ ...data, lastUpdatedText: GLib25.DateTime.new_now_local().format("%H:%M:%S") });
    } catch (error) {
      update({ lastUpdatedText: "Ошибка чтения истории" });
      console.error(error);
    } finally {
      reading = false;
    }
  }
  return {
    binding, refreshQuota,
    retain() {
      users++;
      refresh();
      if (!timer) timer = GLib25.timeout_add(GLib25.PRIORITY_DEFAULT, 15000, () => {
        if (aiProvider() === "opencode") refresh();
        return GLib25.SOURCE_CONTINUE;
      });
    },
    release() {
      if (--users === 0 && timer) {
        GLib25.source_remove(timer);
        timer = 0;
      }
    },
    openConversation(id, path) {
      openAiTerminal([findOpenCode(), ...(id ? ["--session", id] : [])], path);
    }
  };
}
const openCodeUsage = createOpenCodeUsage();

function OpenCodeAiTab() {
  if (findOpenCode()) return jsx(SharedAiTab, {
    ai: openCodeUsage, providerName: "OpenCode", historyWindow: "opencode-chats"
  });
  const [installed, setInstalled] = createState(Boolean(findOpenCode()));
  const [installing, setInstalling] = createState(false);
  const [status, setStatus] = createState("");

  function launchOrInstall() {
    try {
      const program = findOpenCode();
      setInstalled(Boolean(program));
      setStatus("");
      if (program) {
        openAiTerminal([program]);
        IslandController.getDefault().closeImmediate();
        return;
      }

      const process = openAiTerminal(["/usr/bin/bash", "-c", `
        if npm install --global --prefix "$HOME/.local" --allow-scripts=@opencode/cli @opencode/cli &&
           "$HOME/.local/bin/opencode" --version; then
          exit 0
        fi
        printf '\\nНе удалось установить OpenCode. Нажмите Enter, чтобы закрыть окно.\\n'
        read -r
        exit 1
      `]);
      setInstalling(true);
      process.wait_async(null, (child, result) => {
        try {
          child.wait_finish(result);
        } catch (error) {
          console.error(error);
        }
        const available = Boolean(findOpenCode());
        setInstalled(available);
        setInstalling(false);
        setStatus(available ? "" : "Не удалось установить OpenCode");
      });
    } catch (error) {
      console.error(error);
      setStatus("Не удалось открыть терминал");
    }
  }

  return jsxs(Gtk.Box, {
    class: "m3-card ai-chats-launcher-card",
    orientation: Gtk.Orientation.VERTICAL,
    spacing: 8,
    children: [
      jsx(Gtk.Button, {
        class: "ai-open-chats-btn",
        hexpand: true,
        sensitive: installing.as((busy) => !busy),
        label: createComputed(() => {
          if (installing()) return "Установка OpenCode…";
          return installed() ? "Открыть OpenCode" : "Установить OpenCode";
        }),
        onClicked: launchOrInstall
      }),
      jsx(Gtk.Label, {
        class: "metric-sub",
        xalign: 0,
        wrap: true,
        visible: status.as(Boolean),
        label: status
      })
    ]
  });
}

AiTab = () => jsxs(Gtk.Box, {
  orientation: Gtk.Orientation.VERTICAL,
  spacing: 8,
  children: [
    jsx(Gtk.Box, {
      class: "m3-tabs",
      spacing: 4,
      children: [["codex", "Codex"], ["opencode", "OpenCode"]].map(([id, label]) =>
        jsx(Gtk.Button, {
          class: aiProvider.as((selected) => selected === id ? "m3-tab active" : "m3-tab"),
          hexpand: true,
          label,
          onClicked: () => selectAiProvider(id)
        })
      )
    }),
    jsx(With, {
      value: aiProvider,
      children: (provider) => provider === "opencode" ? jsx(OpenCodeAiTab, {}) : jsx(SharedAiTab, {})
    })
  ]
});
