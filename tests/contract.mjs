import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { fromDsh } from '../lib/shared.mjs'

const {
  ActionSchemaResult,
  AppResult,
  AppsResult,
  CapabilitiesResult,
  NativeAppsResult,
  NativeScreenshotResult,
  StateResult,
  WindowsResult,
} = fromDsh('@deepseek-ai/dsh-cua/protocol')

const root = fileURLToPath(new URL('..', import.meta.url))
const helper = fileURLToPath(new URL('../helper/cua_helper.py', import.meta.url))
const python = process.env.PYTHON ?? 'python3'
const child = spawn(python, ['-u', helper], { cwd: root, stdio: ['pipe', 'pipe', 'inherit'] })
let sequence = 0
const pending = new Map()
let buffer = ''

child.stdout.setEncoding('utf8')
child.stdout.on('data', (chunk) => {
  buffer += chunk
  let newline
  while ((newline = buffer.indexOf('\n')) >= 0) {
    const line = buffer.slice(0, newline)
    buffer = buffer.slice(newline + 1)
    if (!line) continue
    const message = JSON.parse(line)
    const waiter = pending.get(message.id)
    if (!waiter) continue
    pending.delete(message.id)
    if (message.error) waiter.reject(new Error(`${message.error.code}: ${message.error.message}`))
    else waiter.resolve(message.result)
  }
})

function call(method, params = {}) {
  const id = `contract-${++sequence}`
  child.stdin.write(`${JSON.stringify({ id, method, params })}\n`)
  return new Promise((resolve, reject) => pending.set(id, { resolve, reject }))
}

try {
  CapabilitiesResult.parse(await call('getCapabilities'))
  const apps = NativeAppsResult.parse(await call('listApps'))
  assert.ok(apps.length >= 0)
  const found = AppsResult.parse(await call('findApps', { query: 'firefox', maxAppMatches: 20 }))
  const selector = found[0]?.id ?? found[0]?.displayName
  if (!selector) {
    console.log('skip: no Firefox desktop entry on this machine')
  } else {
    const selected = AppResult.parse(await call('getApp', { selector }))
    assert.equal(typeof selected.appHandle, 'string')
    const handle = selected.appHandle
    WindowsResult.parse(await call('listWindows', { appHandle: handle }))
    const windows = WindowsResult.parse(await call('listWindows', { appHandle: handle }))
    if (windows[0]) {
      const windowId = windows[0].windowId
      StateResult.parse(
        await call('getState', { appHandle: handle, windowId, maxElements: 100, maxDepth: 10 }),
      )
      NativeScreenshotResult.parse(await call('screenshot', { appHandle: handle, windowId }))
    }
    StateResult.parse(await call('getState', { appHandle: handle, maxElements: 100, maxDepth: 10 }))
    ActionSchemaResult.parse(await call('getActionSchema', { action: 'click' }))
  }
  console.log('contract ok')
} finally {
  child.stdin.end()
  child.kill('SIGTERM')
}
