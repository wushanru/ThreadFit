// Verified local AC03 data. No network, packages or build steps.
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const crypto = require('node:crypto')
const { gunzipSync } = require('node:zlib')
const assert = require('node:assert/strict')
const { StepGame, ClothRuntime, TRACK } = require('./driver.cjs')
const expected = require('./expected.json')
const folder = path.join(__dirname, 'sample')
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex')
const read = file => fs.readFileSync(path.join(folder, file))

function verify() {
  // Hashes detect partial downloads and mismatched versions. They are not signatures.
  for (const [name, hash] of Object.entries(expected.sample)) {
    assert.equal(sha(read(name)), hash, 'Sample version mismatch: ' + name)
  }
  const manifest = JSON.parse(read('manifest.json'))
  const files = new Set()
  let total = 0
  for (const [name, blocks] of Object.entries(manifest.chunks)) {
    for (const [hash, length] of blocks) {
      assert.match(hash, /^[0-9a-f]{64}$/)
      const file = 'data/' + hash + '.bin'
      const bytes = read(file)
      assert.equal(bytes.length, length, name + ' size: ' + file)
      assert.equal(sha(bytes), hash, name + ' SHA-256: ' + file)
      files.add(file)
      total += length
    }
  }
  assert.equal(files.size, manifest.parts)
  assert.equal(total, manifest.bytes)
  console.log('PASS', files.size, 'blocks,', Object.keys(manifest.chunks).length,
    'resources including body and texture,', total, 'bytes.')
  return { manifest, files }
}

function openSample() {
  const { manifest } = verify()
  function load(key) {
    assert(Object.hasOwn(manifest.chunks, key))
    const data = Buffer.concat(manifest.chunks[key].map(([hash]) => read('data/' + hash + '.bin')))
    if (key === 'texture') return Uint8Array.from(data).buffer // PNG
    const raw = gunzipSync(data, { maxOutputLength: 128 * 1024 * 1024 })
    if (key !== 'actor') assert.equal(sha(raw), expected.resourceDigests[key], key)
    return Uint8Array.from(raw).buffer
  }
  const game = () => StepGame.build({
    wasm: load('wasm'), profile: load('profile'), mesh: load('mesh'), track: TRACK
  }, ClothRuntime, load)
  return { load, game, manifest }
}

module.exports = { openSample, verify, folder }
