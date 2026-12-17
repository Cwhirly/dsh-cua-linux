# dsh-cua-linux 开发指南

这是 DeepSeek Harness 的 Linux Computer Use provider。`index.mjs` 和 `lib/` 是
Node ESM 插件与通道层，`helper/cua_linux/` 是 Python helper。`DESIGN.md` 记录
后端和协议设计，`README.md`、`README.zh.md` 是用户文档。

## 开始之前

1. 用 `direnv allow` 或 `nix develop` 进入开发 shell。工具由 flake 提供，不要用
   局部 pip、npm 安装替代。缺少系统工具时先问维护者，不要静默降级。
2. 每个克隆运行一次 `just hooks`，安装约定式提交检查 hook。
3. 改动后运行 `just check`。有 DSH 安装时再运行 `just contract`；`just verify`
   会依次执行 `check` 和 `contract`。

常用命令：

- `just fmt`、`just fmt-check`、`just lint`：Python 用 Ruff，JS/JSON 用 Prettier，
  Nix 用 nixfmt，工作流用 actionlint。
- `just test`：Python 单元测试。
- `just contract`：官方 `@deepseek-ai/dsh-cua/protocol` 契约检查，需要
  `DSH_INSTALL_DIR` 或从装有 DSH 的 shell 运行。
- `just commit-msg HEAD~1..HEAD`：检查提交信息。
- `just hooks`：设置 `core.hooksPath=.githooks`。

## 代码与测试

- 行为变化要加回归测试。先确认没有该改动的测试会失败，再写实现。
- Python 保持 Ruff 格式与 lint 通过；JavaScript/JSON 保持 Prettier 通过。
- 用户可见的行为、配置和后端状态变化，要同步更新 `README.md`、`README.zh.md`
  和 `DESIGN.md`，英文和中文文档保持一致。
- 单元测试不启动 GUI。需要真实键鼠或窗口的验证只在无头会话里做，例如
  `umbriel-headless`、嵌套 compositor 或 Xvfb；不要移动或输入用户主桌面的
  指针和键盘。
- 依赖和系统工具的问题不要藏起来：缺依赖就明确报错或说明未验证，不用 `|| true`
  或吞掉异常的方式让检查通过。
- 不提交 `.research/`、`.direnv/`、`.venv/`、缓存或其他临时输出。
- 只改与任务有关的文件，避免顺手格式化整份无关代码。

## 提交信息

- 使用 Conventional Commits，主题用英文。常见类型：`feat`、`fix`、`docs`、
  `refactor`、`test`、`chore`、`ci`、`build`、`perf`。破坏性变更加 `!`。
- 主题不超过 72 个字符，描述具体行为，不加结尾句号。一个提交只做一件逻辑上的
  事；正文写清原因。
- 本地 hook 由 `just hooks` 安装；跳过它要用 `git commit --no-verify`，并且要有
  明确理由。
- 没有明确授权不要 `git push`。推送前先用 `just commit-msg` 检查待推送范围。

## 环境限制

- 默认 helper Python 是 `/usr/bin/python3`，可在 provider 配置的 `pythonPath`
  改动。Nix 开发 shell 的 `python3` 已带 PyGObject，`just test` 用它。
- 真实桌面测试需要合成器提供 wlroots 虚拟指针/键盘和 screencopy，或 X11 的
  `wmctrl`、`xdotool`、`xclip`、ImageMagick。GNOME、KDE 的 Wayland 仍不在支持
  范围内。
- Git 的远端历史已经发布，不要重写。尚未推送的本地提交可以按约定式提交消息
  修正。
