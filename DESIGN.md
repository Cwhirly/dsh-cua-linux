# dsh-cua-linux 设计

给 DeepSeek Harness 提供 Linux 桌面操作能力，复用官方 `@deepseek-ai/dsh-cua`
的应用授权、操作日志、结果解码和工具注册。provider 只负责 Linux 上的原生执行。

## 目标

- 一个 provider 包覆盖多个 Linux 桌面环境。
- 合成器差异集中在 `backends/`，应用发现、无障碍、CUA 操作不感知合成器。
- 每个文件只做一件事，协议层不混入合成器命令，操作层不直接拼 `wdotool` 参数。

## 分层

```
DSH Host
  index.mjs               Cordis 插件入口，调用 installCua
  lib/channel.mjs         启动 Python helper，维护 JSONL 管道和退出清理
  lib/guidance.mjs        发给模型的 Linux 平台说明
        │  JSONL {id, method, params}
        ▼
Python helper
  cua_helper.py           入口，只负责构造 Service
  cua_linux/protocol.py   读帧、工作线程、取消、回帧
  cua_linux/service.py    持有连接状态（句柄、快照、按住的输入）
  cua_linux/ops_*.py      把 CUA 方法映射到服务对象
  cua_linux/apps.py       desktop 条目、窗口归并、图标、启动
  cua_linux/accessibility.py  AT-SPI → AX 文本、元素动作
  cua_linux/input.py      wdotool / xdotool 驱动
  cua_linux/clipboard.py  wl-clipboard / xclip
  cua_linux/windows.py    Window 数据模型和坐标换算
  cua_linux/backends/     各合成器的窗口发现、聚焦、截图
```

Node 侧只做三件事：注册 provider、启动 helper、把配置通过环境变量交给 helper。
所有桌面逻辑在 helper 中，便于单测和不启动 DSH 直接验证。

## 数据模型

`Window` 保存合成器的逻辑坐标（global logical），每个窗口带所属输出的
`scale`。对外的 `bounds` 统一换算成物理像素：

```
physical = logical * scale
```

输入统一使用全局物理像素。截图通过合成器区域截图接口按逻辑坐标取得，
PNG 的实际尺寸作为像素尺寸返回。Host 依赖 `bounds` 与截图像素的差异完成
模型坐标到原生坐标的换算，provider 不重复实现这个换算。

## 后端范围

| 后端 | 窗口发现 | 输入 | 截图 | 状态 |
|---|---|---|---|---|
| Umbriel | `umbriel windows --json` | `wdotool --backend wlr-protocols` | `grim -g` | 已实现，无头会话实测 |
| Sway | `swaymsg -t get_tree` | 同上 | `grim -g` | 已实现，嵌套 1.12 实测浮动重叠窗口 |
| Hyprland | `hyprctl clients -j` | 同上 | `grim -g` | 已实现，嵌套 0.57.2（scale 2）实测平铺与重叠浮动窗口 |
| X11 | `wmctrl -lGpx` | `xdotool` | ImageMagick `import` | 已实现，Xvfb + Openbox 实测重叠窗口 |
| niri | `niri msg --json windows` 与 `window-geometries` | 同上 | `grim -g` | 已实现，嵌套 26.04 实测平铺与完全重叠浮动窗口 |

Wayland 侧要求合成器实现 virtual pointer/keyboard 和 wlroots screencopy。
窗口级截图是输出区域裁剪，被遮挡的窗口会截到遮挡内容，这是协议限制。

niri 的窗口几何通过 `window-geometries` 查询，缩放从输出信息推导。GNOME、KDE
需要 portal 或 libei，不在本包范围内。

重叠浮动窗口单独验证过。niri 的 `focus-window` 会把浮动窗口抬到上层；
Hyprland 0.57.2 的 `hl.dsp.focus` 只改变活动窗口，不改变浮动层级，因此
`_focus` 会对浮动窗口再发送 `hl.dsp.window.bring_to_top()`，旧接口回退到
`bringactivetotop`。被 pinned 的窗口处于更高层，坐标点击仍可能落在它上面；
AT-SPI 动作不依赖焦点或置顶。

Sway 和 X11 也实测了重叠窗口。Sway 1.12 的 `focus` 会抬起浮动窗口，X11 在
Openbox 下由 `wmctrl -ia` 激活并抬起目标。X11 的窗口截图由 `import -window`
直接读取，遮挡区域可能是黑色或未定义像素，与 Wayland 的输出裁剪不同。
X11 的窗口类名通过 `xdotool getwindowclassname` 获取，避免点号形式的
WM_CLASS 被截成错误的应用名。

## CUA 方法

25 个模型方法全部实现：

```
getCapabilities listApps findApps getApp launchApp listWindows getState
activate show screenshot listActions getActionSchema performAction invoke
mouseMove toggleMouse click drag scroll typeText paste pressKey
sendKeyEvent setValue selectText
```

宿主方法实现 `permissionStatus`、`requestPermission`、`openPermissionSettings`、
`applicationIcons`、`getHeldInputs`、`releaseHeldInputs`。

`getState` 保留 Host 要求的约束：请求没给 `windowId` 时，返回的 `windowId`
必须是 `null`；真正读取的窗口另用 `focusedWindowId` 表达。`show`/`activate`
返回实际操作到的窗口。

## 系统输入开关

内置插件的 `ui-cua.blockSystemInput` 偏好通过 `cuaInputPreference` 提供给
provider。新建 helper 时把当前值交给环境变量，偏好变化时 Host 通过 stdin
控制帧通知现有 helper。helper 关闭输入时拒绝所有系统级键鼠操作，并在空闲或
当前操作完成后释放按住的键和鼠标按钮。AT-SPI 动作、窗口读取和截图不受影响。

## 无障碍

通过 AT-SPI2 读取应用和窗口。元素 ID 只在对应快照内有效，快照用有界 LRU
保存。读取失败或丢失时返回可读的文本说明，模型可以退回截图坐标。

无障碍动作优先走 AT-SPI Action、Text、EditableText、Value 接口，不需要
移动系统指针。接口不可用时返回 `dispatched: false`，不偷偷改为点击。

## 权限

Linux 上不使用 macOS 的辅助功能授权，也不使用 Windows 的 helper 授权。
当前官方共享层的 `permissionStatus` 结构只定义 macOS 和 Windows，因此首版
provider 在该方法上返回 macOS 形状的可用性报告（AT-SPI 和捕获各自的可用性），
`getCapabilities` 仍报告 `platform: "linux"`。共享层补上 Linux 平台结构后，
这里可以直接改为 `platform: "linux"`，不需要改动后端代码。

## 不做的事

- 不复制官方 `dsh-cua` 的实现，只依赖它的公开包导出。
- 不在 provider 里处理应用授权和用户确认，这些由共享层完成。
- 不模拟 Windows/macOS 的权限模型。
- 不承诺后台向未聚焦窗口注入输入；Wayland 虚拟设备输入是系统级输入。
