# dsh-cua-linux

Linux Computer Use provider for DeepSeek Harness. It reuses the official
`@deepseek-ai/dsh-cua` authorization, tool registration and result decoding,
and owns only the desktop operations.

## Capabilities

- Implements all 25 CUA model operations.
- Groups windows through Freedesktop desktop entries, including icons and launch.
- Reads application trees through AT-SPI2 and invokes AT-SPI actions, text,
  editable-text and value interfaces.
- Sends pointer and keyboard input through compositor virtual devices.
- Returns window-region captures as physical-pixel PNG images.

Backend status:

| Backend | Discovery | Input and capture | Status |
|---|---|---|---|
| Umbriel | `umbriel windows --json` | `wdotool`, `grim` | Headless session verified AT-SPI, invoke, setValue, click, typeText, paste and capture; no input was sent to the main desktop |
| Sway | `swaymsg -t get_tree` | same | Nested Sway 1.12 session verified discovery, capture, AT-SPI, click, typeText and overlapping floating windows |
| Hyprland | `hyprctl clients -j` | same | Nested Hyprland 0.57.2 session at scale 2 verified discovery, capture, AT-SPI, element and coordinate clicks, and typeText; overlapping floating windows were also verified, with a bring-to-top step after focus |
| niri | `niri msg --json windows` and `window-geometries` | same | Nested niri 26.04 session verified discovery, capture, AT-SPI, element click and typeText; two fully overlapping floating windows were also verified for focus, raising and coordinate click |
| X11 | `wmctrl -lGpx` | `xdotool`, ImageMagick `import` | Xvfb + Openbox session verified discovery, capture, AT-SPI, click, typeText and overlapping windows |

## Requirements

Wayland backends need `wdotool`, `grim`, `wl-clipboard`, and the compositor's
query tool (`umbriel`, `swaymsg`, `hyprctl` or `niri`). Wdotool state must
expose the virtual pointer and keyboard protocols.

X11 needs `wmctrl`, `xdotool`, `xclip` and ImageMagick `import`.

Accessibility and icons need Python GObject bindings (`python-gobject` on Arch,
`python3-gi` on Debian) and `at-spi2-core`. Without them the provider still
works with screenshots and coordinates; trees use a text fallback and icons
may be empty.

The helper uses `/usr/bin/python3` by default. Set `pythonPath` for Nix or
another Python installation.

## Install

In the DSH Web Plugins page choose Add plugin and point it at this directory.
From a shell:

```sh
dsh plugin --profile web add /absolute/path/to/dsh-cua-linux
```

The bundle patch:

1. enables the built-in Computer use plugin (`ui-cua.enabled = true`, system
   input requests enabled);
2. replaces the platform group with this provider while keeping the built-in
   provider registry.

The provider row id is `cua-linux`, inside the `cua-runtime` group.

If another desktop plugin such as `dsh-computer-use` is installed, disable it
in Plugins to avoid exposing two tool families (`computer_*` and `cua`).

## Configuration

| Field | Default | Meaning |
|---|---|---|
| `backend` | `auto` | `auto`, `umbriel`, `sway`, `hyprland`, `niri` or `x11` |
| `pythonPath` | `/usr/bin/python3` | Python that starts the helper |
| `helperPath` | shipped `helper/cua_helper.py` | Absolute helper script path |
| `wdotoolPath` | `PATH` | wdotool executable |
| `grimPath` | `PATH` | grim executable |
| `xdotoolPath` | `PATH` | X11 input executable |
| `importPath` | `PATH` | X11 capture executable |
| `typeDelayMs` | `12` | Inter-character delay for `wdotool type` and the XWayland per-key path |
| `offerSkill` | `false` | Register the official `computer-use` skill; this bundle sets it to `true` |
| `requireSystemInputApproval` | `true` | Ask before the first explicit system input in a session |

Automatic selection checks `UMBRIEL_SOCKET` and `XDG_CURRENT_DESKTOP` first,
then `SWAYSOCK`, `HYPRLAND_INSTANCE_SIGNATURE`, `NIRI_SOCKET`, and finally
`DISPLAY` for X11.

## Behavior and limitations

- Pointer and keyboard input uses system virtual devices. `click`, `drag`,
  `scroll`, `typeText`, `paste`, `pressKey` and `sendKeyEvent` focus the target
  window first. `mouseMove` only moves the pointer. `toggleMouse` and
  `sendKeyEvent` down events are released by connection cleanup.
- When windows overlap, changing focus alone may not bring a floating window to
  the top. The Hyprland backend now raises floating targets after focusing;
  niri's and Sway's focus actions and X11 `wmctrl -ia` raised them in the tested
  sessions. Pinned always-on-top windows remain above a regular target, so a
  coordinate click over a covered pixel can land on the pinned window. AT-SPI
  element actions can still work on an unfocused or covered window when the
  application exposes the control.
- Turning off Allow requests to use the system mouse and keyboard in the
  Computer use page makes this provider reject every system-level pointer and
  keyboard operation (`click`, `drag`, `scroll`, `typeText`, `paste`,
  `pressKey`, `sendKeyEvent`) with `SYSTEM_INPUT_DISABLED`. AT-SPI element
  actions, window reads and screenshots stay available. Held inputs are
  released when the switch is turned off.
- Wayland window capture crops the compositor output. Covering windows appear in
  the image; a fully obscured surface cannot be read and server decorations may
  be absent. On X11, `import -window` reads the target window directly; covered
  regions may be black or contain undefined pixels, and focus/raise makes them
  capture correctly.
- AT-SPI2 coverage varies. GTK 4, Chromium-based apps and custom drawing may
  expose no bounds or a partial tree. Use screenshots and coordinates then.
- Restoring a minimized window is best-effort. Umbriel's restore action picks
  the latest minimized window on the workspace, not necessarily the target.
- Native Wayland windows receive text from one `wdotool type` invocation.
  XWayland windows use per-key keysyms for ASCII and the transient keymap for
  non-ASCII text, which can arrive corrupted. Clipboard restore preserves plain
  text only; non-text clipboard content may be lost.
- Mixed-scale multi-monitor global coordinates are not verified. Window bounds
  are physical pixels derived from the output scale.
- The official `dsh-cua` permission shape only defines macOS and Windows. This
  provider reports `platform: "linux"` in `getCapabilities`, while its
  `permissionStatus` returns a macOS-shaped availability report for the shared
  plugin page. The page therefore shows macOS-style System Permissions; Linux
  needs no such OS grant. Remove this adapter once the shared layer defines a
  Linux platform.

## Development

The Nix flake provides Python with PyGObject, Node, Ruff, Prettier, nixfmt,
actionlint and just. Enter the shell with `nix develop`, or run `direnv allow`
once to load it automatically. Run `just hooks` once per clone to install the
Conventional Commit message hook.

| Command | Purpose |
| --- | --- |
| `just fmt` | Format Python, JavaScript/JSON and Nix |
| `just lint` | Check formatting, Ruff and workflow files |
| `just test` | Run the Python unit tests |
| `just check` | `lint` + `test` |
| `just contract` | Check the helper against an installed DSH protocol package |
| `just verify` | `check` + `contract` |

CI runs `just lint`, `just test` and checks commit messages in the pushed or
pull-request range.

## Tests

```sh
just test
just contract
```

`contract.mjs` validates helper replies against
`@deepseek-ai/dsh-cua/protocol`. Run it from a DSH-launched shell, or set
`DSH_INSTALL_DIR`:

```sh
DSH_INSTALL_DIR=$(dirname "$(dirname "$(readlink -f "$(command -v dsh)")")") PYTHON=/usr/bin/python3 node tests/contract.mjs
```

`tests/gtk_fixture.py` is a GTK3 window for manual AT-SPI and input checks in a
headless Umbriel session; the automatic tests do not start it.

## Layout

```
index.mjs             Cordis entry and provider configuration
lib/                  Helper channel, guidance and DSH shared package resolution
helper/cua_linux/     Python helper
  protocol.py         JSONL connection, worker and cancellation
  service.py          Per-connection state
  apps.py             Freedesktop entries, grouping, icons and launch
  accessibility.py    AT-SPI2 tree and element operations
  input.py            wdotool / xdotool drivers
  backends/           Window discovery, focus and capture per compositor
```

## License

MIT.
