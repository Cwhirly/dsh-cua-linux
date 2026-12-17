# dsh-cua-linux

DeepSeek Harness 的 Linux 电脑操作 provider。它使用官方 `@deepseek-ai/dsh-cua`
的授权、工具注册和结果解码，桌面操作由本包的后端完成。

## 能做什么

- 把 CUA 的 25 个模型方法接到 Linux 桌面。
- 通过 Freedesktop desktop 条目归并应用，提供图标、启动和持久授权身份。
- 通过 AT-SPI2 读取无障碍树，并对元素执行 Action、Text、EditableText 和 Value 操作。
- 通过合成器虚拟指针和键盘输入鼠标、键盘和文本。
- 截图返回窗口区域的物理像素图像。

下表是当前支持范围。“实测”只指本机验证过的部分，不等于跨环境保证。

| 后端 | 窗口发现 | 输入与截图 | 验证状态 |
|---|---|---|---|
| Umbriel | `umbriel windows --json` | `wdotool`、`grim` | 本机无头会话已验证 AT-SPI、invoke、setValue、click、typeText、paste 和截图；主桌面未注入输入 |
| Sway | `swaymsg -t get_tree` | 同上 | 在无头会话中嵌套 Sway 1.12 实测窗口发现、截图、AT-SPI、点击、typeText，并验证重叠浮动窗口 |
| Hyprland | `hyprctl clients -j` | 同上 | 在无头会话中嵌套 Hyprland 0.57.2（scale 2）实测窗口发现、截图、AT-SPI、元素点击、坐标点击和 typeText；另测重叠浮动窗口，聚焦后补置顶可恢复正确点击 |
| niri | `niri msg --json windows` 与 `window-geometries` | 同上 | 在无头会话中嵌套 niri 26.04 实测窗口发现、截图、AT-SPI、元素点击和 typeText；另测两个完全重叠的浮动窗口，聚焦、置顶和坐标点击正常 |
| X11 | `wmctrl -lGpx` | `xdotool`、ImageMagick `import` | 在 Xvfb + Openbox 中实测窗口发现、截图、AT-SPI、点击、typeText 和重叠窗口 |

## 依赖

Wayland 后端需要：

- `wdotool`（输入，要求合成器提供 `zwlr_virtual_pointer` 和 `zwp_virtual_keyboard`）
- `grim`（窗口区域截图）
- `wl-clipboard`（粘贴与剪贴板恢复）
- 当前合成器自己的窗口查询工具，如 `umbriel`、`swaymsg`、`hyprctl` 或 `niri`

X11 后端需要：

- `wmctrl`
- `xdotool`
- `xclip`
- ImageMagick 的 `import`

无障碍和图标需要 Python 的 GObject 绑定（Arch 上是 `python-gobject`，Debian
上是 `python3-gi`）和 `at-spi2-core`。没有这些时，provider 仍可用截图与坐标，
无障碍树会退回到文本说明，应用图标可能为空。

helper 默认使用 `/usr/bin/python3`。Nix、虚拟环境或其他发行版从别处提供
Python 时，在 provider 配置里设置 `pythonPath`。

## 安装

在 DSH Web 的“插件”页选择“添加插件”，指向本目录。也可以把目录加入 profile：

```sh
dsh plugin --profile web add /absolute/path/to/dsh-cua-linux
```

本包的 `cordis.patch.yml` 会做两件事：

1. 打开内置的电脑操作插件（`ui-cua.enabled = true`，允许请求系统输入）。
2. 用本 provider 替换默认的平台组，保留内置的 provider registry。

安装后，在新的会话里让智能体操作桌面即可。本包里配置的 provider 行 id 是
`cua-linux`，配置位于 `cua-runtime` 组的子行中。

如果之前装过 `dsh-computer-use` 等第三方桌面插件，建议在“插件”页停用它，
避免同时出现 `computer_*` 和 `cua` 两套工具。

## 配置

provider 支持这些配置：

| 字段 | 默认值 | 说明 |
|---|---|---|
| `backend` | `auto` | `auto`、`umbriel`、`sway`、`hyprland`、`niri` 或 `x11` |
| `pythonPath` | `/usr/bin/python3` | 启动 helper 的 Python |
| `helperPath` | 包内 `helper/cua_helper.py` | helper 脚本的绝对路径 |
| `wdotoolPath` | 从 `PATH` 查找 | `wdotool` 可执行文件 |
| `grimPath` | 从 `PATH` 查找 | `grim` 可执行文件 |
| `xdotoolPath` | 从 `PATH` 查找 | X11 输入 |
| `importPath` | 从 `PATH` 查找 | X11 截图 |
| `typeDelayMs` | `12` | `wdotool type` 与 XWayland 逐键路径的字符间隔 |
| `offerSkill` | `false` | 是否注册官方的 `computer-use` skill；本包的 patch 设为 `true` |
| `requireSystemInputApproval` | `true` | 是否在首次显式请求系统输入时询问用户 |

`auto` 按环境变量判断：`UMBRIEL_SOCKET` 或 `XDG_CURRENT_DESKTOP` 含
`umbriel` 时选 Umbriel，之后依次看 `SWAYSOCK`、`HYPRLAND_INSTANCE_SIGNATURE`、
`NIRI_SOCKET`，最后按 `DISPLAY` 选择 X11。

## 行为与限制

- 输入走系统级虚拟设备。`click`、`drag`、`scroll`、`typeText`、`paste`、
  `pressKey`、`sendKeyEvent` 会先把目标窗口切到前台；`mouseMove` 只移动指针。
  `toggleMouse` 和 `sendKeyEvent` 按住的状态会在连接清理时释放。
- 窗口相互遮挡时，焦点切换不一定把目标窗口抬到最上层。Hyprland 后端现在
  聚焦浮动窗口后会额外请求置顶；niri、Sway 的聚焦动作和 X11 的 `wmctrl -ia`
  在实测会话里会置顶。固定窗口（pinned/always-on-top）仍位于更高层，覆盖
  区域的坐标点击可能落在它上面。AT-SPI 元素动作在窗口未聚焦或被遮挡时仍可
  使用，前提是应用暴露了控件。
- 插件页的“允许请求使用系统鼠标和键盘”关闭后，provider 会拒绝所有系统级指针和
  键盘操作（`click`、`drag`、`scroll`、`typeText`、`paste`、`pressKey`、
  `sendKeyEvent`），返回 `SYSTEM_INPUT_DISABLED`。AT-SPI 元素动作、窗口读取和
  截图仍然可用。关闭开关时会释放按住的输入。
- Wayland 窗口截图是合成器输出区域的裁剪，被其他窗口遮挡时会截到遮挡内容。
  它不能读取被完全遮住的表面，也不保证包含服务端装饰条。X11 后端用
  `import -window` 直接读取目标窗口，被遮挡的区域可能是黑色或未定义像素，
  聚焦并置顶后可以正常截图。
- 无障碍树依赖应用的 AT-SPI2 实现。GTK 4、Chromium 系和部分自绘界面可能没有
  坐标或完整子树；没有树时模型需要改用截图和坐标。
- `show()` 恢复最小化窗口是后端尽力而为。Umbriel 的恢复动作按工作区找最近一个
  最小化窗口，不保证正好是目标窗口。
- 原生 Wayland 窗口的文本用一次 `wdotool type` 发送；XWayland 窗口的 ASCII 文本
  走逐键 keysym 路径，非 ASCII 文本仍用临时键盘映射，可能收到错误字符。剪贴板
  恢复只保存纯文本；原本的非文本剪贴板内容可能丢失。
- 多显示器不同缩放比例下的全局坐标尚未实测。窗口 bounds 按所属输出的 scale
  换算为物理像素。
- 当前官方 `dsh-cua` 的权限结构只定义 macOS 和 Windows。provider 的
  `getCapabilities` 报告 `platform: "linux"`，而供内置插件页使用的
  `permissionStatus` 暂时返回 macOS 形状的可用性报告。插件页因此仍显示 macOS
  风格的“系统权限”卡片；这不代表 Linux 需要 macOS 授权。共享层加入 Linux
  平台后可以去掉这个兼容层。

## 开发环境

Nix flake 提供带 PyGObject 的 Python、Node、Ruff、Prettier、nixfmt、actionlint
和 just。用 `nix develop` 进入，或运行一次 `direnv allow` 让 direnv 自动加载。
每个克隆运行一次 `just hooks` 安装约定式提交检查 hook。

| 命令 | 用途 |
| --- | --- |
| `just fmt` | 格式化 Python、JavaScript/JSON 和 Nix |
| `just lint` | 检查格式、Ruff 和工作流文件 |
| `just test` | 运行 Python 单元测试 |
| `just check` | `lint` + `test` |
| `just contract` | 用已安装的 DSH 协议包检查 helper |
| `just verify` | `check` + `contract` |

CI 会运行 `just lint`、`just test`，并检查推送或 pull request 范围内的提交信息。

## 验证

本仓库自带：

- `tests/`：Python 单元测试，覆盖按键映射、窗口坐标、后端 JSON 解析、CUA 操作和
  held input 清理。
- `tests/contract.mjs`：启动真实 helper，用 `@deepseek-ai/dsh-cua/protocol`
  校验能力、应用、窗口、无障碍状态、截图和动作 schema 的返回值。

```sh
just test
just contract
```

`contract.mjs` 需要能解析官方 `@deepseek-ai/dsh-cua`。在 DSH 启动的 shell 里
直接运行，或设置 `DSH_INSTALL_DIR` 后运行：

```sh
DSH_INSTALL_DIR=$(dirname "$(dirname "$(readlink -f "$(command -v dsh)")")") PYTHON=/usr/bin/python3 node tests/contract.mjs
```

`tests/gtk_fixture.py` 是一个用于无头 Umbriel 会话手工验证 AT-SPI 和输入的
GTK3 窗口，不参与自动单元测试。

## 开发

代码分为三层：

```
index.mjs            Cordis entry and provider configuration
lib/                 Helper channel, guidance, DSH shared package resolution
helper/cua_linux/    Python helper
  protocol.py        JSONL connection, worker, cancellation
  service.py         Per-connection state
  apps.py            Freedesktop entries, grouping, icons, launch
  accessibility.py   AT-SPI2 tree and element operations
  input.py           wdotool / xdotool drivers
  backends/          Window discovery, focus and capture per compositor
```

新增合成器时优先实现 `backends/base.py` 的 `Backend`，复用
`backends/wayland.py` 的输入和截图；不要修改 `ops_*` 来适配单个合成器。

## License

MIT。
