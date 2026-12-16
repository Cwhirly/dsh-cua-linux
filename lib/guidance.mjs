const LINUX_NOTES = `On Linux this provider uses the compositor's virtual pointer and keyboard for mouse and keyboard operations. Those operations move the system pointer and send input to the focused window, so the provider focuses the target window first; element actions still use AT-SPI and do not need the foreground. A target window that is covered by another window can be captured together with the covering content; screenshots are a crop of the compositor output, not an isolated surface.

Modifier names control, ctrl, alt, option, shift, win, command, cmd and super are accepted; command, win and super mean the Super key. Key names use XKB names such as Return, Escape, Tab, BackSpace, Delete, Home, End, Page_Up, Page_Down, Left, Right, Up, Down and F1. If an application exposes no AT-SPI tree, use a screenshot and window coordinates.

The desktop backend is selected at helper start. Applications are grouped by their Freedesktop desktop entry when one matches, otherwise by their executable or compositor app_id. A window's bounds are physical pixels; screenshots are physical pixels of a crop of the compositor output.`

export function linuxGuidance(commonGuidance, placeholder, _systemInput) {
  return commonGuidance.replace(placeholder, `${LINUX_NOTES}\n\n`)
}
