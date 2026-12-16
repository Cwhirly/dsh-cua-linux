import { isAbsolute, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createChannel } from './lib/channel.mjs'
import { linuxGuidance } from './lib/guidance.mjs'
import {
  COMMON_GUIDANCE,
  CuaConfigFields,
  PLATFORM_INPUT_NOTES,
  Schema,
  installCua,
} from './lib/shared.mjs'

const METHODS = [
  'activate', 'click', 'drag', 'findApps', 'getActionSchema', 'getApp',
  'getCapabilities', 'getState', 'invoke', 'launchApp', 'listActions',
  'listApps', 'listWindows', 'mouseMove', 'paste', 'performAction',
  'pressKey', 'screenshot', 'scroll', 'selectText', 'sendKeyEvent',
  'setValue', 'show', 'toggleMouse', 'typeText',
]

const CAPABILITIES = {
  platform: 'linux',
  systemInput: true,
  methods: METHODS,
  appLevelAccessibility: true,
  keyboard: ['app', 'window'],
  browser: false,
  coordinateSpace: 'screenshot-pixels',
}

export const name = 'cua-linux'

export const inject = [
  'computerUse',
  'tools',
  'systemPrompt',
  'subprocess',
  'agents',
]

export const Config = Schema.object({
  ...CuaConfigFields,
  backend: Schema.union([
    Schema.const('auto'),
    Schema.const('umbriel'),
    Schema.const('sway'),
    Schema.const('hyprland'),
    Schema.const('niri'),
    Schema.const('x11'),
  ]).default('auto'),
  pythonPath: Schema.string().min(1).default('/usr/bin/python3'),
  wdotoolPath: Schema.string(),
  grimPath: Schema.string(),
  xdotoolPath: Schema.string(),
  importPath: Schema.string(),
  typeDelayMs: Schema.number().step(1).min(0).max(1000).default(12),
})

export async function apply(ctx, config) {
  const helperPath = resolve(
    config.helperPath ?? fileURLToPath(new URL('./helper/cua_helper.py', import.meta.url)),
  )
  if (!isAbsolute(helperPath))
    throw new Error('Linux CUA helperPath must be absolute')

  const helperOptions = {
    pythonPath: config.pythonPath,
    backend: config.backend,
    wdotoolPath: config.wdotoolPath,
    grimPath: config.grimPath,
    xdotoolPath: config.xdotoolPath,
    importPath: config.importPath,
    typeDelayMs: config.typeDelayMs,
  }

  installCua(ctx, config, {
    helperPath,
    createChannel: (owner, native) => createChannel(owner, native, helperOptions),
    getGuidance: (_kind, systemInput) => linuxGuidance(
      COMMON_GUIDANCE,
      PLATFORM_INPUT_NOTES,
      systemInput,
    ),
    capabilities: CAPABILITIES,
    acceptsPidSelector: true,
    heldInputState: true,
    permissionParameters: (_method, permission) => ({ permission }),
  })
}
