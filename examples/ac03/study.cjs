// One reproducible experiment with the bundled data. No build, graphics API or network.
'use strict'
const fs = require('node:fs')
const assert = require('node:assert/strict')
const { openSample } = require('./sample.cjs')
const names = ['Skirt', 'Coat', 'Ties', 'Waist', 'Inner', 'BodyProxy', 'Shoes', 'Unused', 'CoatTrim']

// Reconstruct the visible torso, arms, legs and lining from the moving collision
// carrier. This is the same mapping as formRendererGL in sample/run.html.
function form(o, sample) {
  const raw = sample.load('actor')
  const body = sample.manifest.actor.meshes[0]
  const view = ([at, size], Type) => new Type(raw, at, size / Type.BYTES_PER_ELEMENT)
  const ids = view(body.idx, Uint16Array)
  const weights = view(body.coef, Float32Array)
  const proxy = o.a.patches[5]
  const cage = o.a.read(proxy.x, proxy.n * 3)
  const x = new Float32Array(body.n * 3)
  const tri = []
  for (let i = 0; i < x.length; i += 3) {
    for (let a = 0; a < 3; ++a) {
      x[i+a] = weights[i]   * cage[3*ids[i]+a] +
               weights[i+1] * cage[3*ids[i+1]+a] +
               weights[i+2] * cage[3*ids[i+2]+a]
    }
  }
  for (const material of body.mats) {
    let index = 0
    for (const delta of view(material.tri, Int32Array)) tri.push(index += delta)
  }
  assert(x.every(Number.isFinite) && tri.every(t => t >= 0 && t < body.n))
  return { name: 'Form', x, tri }
}

function layer(o, id) {
  const m = o.a.patches[id]
  // Copy views before the next tick or a WASM memory growth.
  return { name: names[id], x: o.a.read(m.x, 3 * m.n).slice(),
    tri: new Uint32Array(o.a.memory, m.tri, m.count).slice() }
}

// Optional geometry-only snapshot for local inspection. A new file is required.
function saveObj(filename, parts) {
  const fd = fs.openSync(filename, 'wx')
  try {
    fs.writeFileSync(fd, '# ThreadFit AC03 | local study only, see sample/SAMPLE.md | metres, Y up\n')
    let offset = 1
    for (const { name, x, tri } of parts) {
      assert(x.every(Number.isFinite) && tri.length % 3 === 0 && tri.every(t => t < x.length/3))
      const lines = ['o ' + name]
      for (let i = 0; i < x.length; i += 3)
        lines.push('v ' + x[i] + ' ' + x[i+2] + ' ' + -x[i+1])
      for (let i = 0; i < tri.length; i += 3)
        lines.push('f ' + (offset+tri[i]) + ' ' + (offset+tri[i+1]) + ' ' + (offset+tri[i+2]))
      fs.writeFileSync(fd, lines.join('\n') + '\n')
      offset += x.length / 3
    }
  } finally { fs.closeSync(fd) }
  console.log('OBJ', filename, parts.map(p => p.name).join(', '))
}

async function main() {
  const args = process.argv.slice(2)
  if (args.length && (args.length !== 2 || args[0] !== '--obj' || !/\.obj$/i.test(args[1])))
    throw Error('Usage: node examples/ac03/study.cjs [--obj new-file.obj]')
  const sample = openSample()
  const o = await sample.game()
  // The actor stays still. Hold the same pose and change just one wind source.
  const still = [0, 1, 2].map(id => layer(o, id))
  const before = form(o, sample)
  o.wind = 5 // m/s
  o.bearing = Math.PI / 2 // toward +X
  for (let tick = 0; tick < 120; ++tick) o.tick(null, false, false)
  o.publish()
  const after = form(o, sample)
  assert.deepEqual(after.x, before.x, 'Form moved during the fixed-pose test')
  console.log('PASS fixed form:', after.x.length / 3, 'vertices. Still air vs 5 m/s after 120 ticks.')
  console.table(still.map(({name, x}, id) => {
    const b = layer(o, id).x
    let sum = 0, max = 0
    for (let i = 0; i < x.length; i += 3) {
      const mm = 1000 * Math.hypot(x[i]-b[i], x[i+1]-b[i+1], x[i+2]-b[i+2])
      sum += mm
      max = Math.max(max, mm)
    }
    assert(Number.isFinite(sum) && max > 0, name + ': no measurable response or invalid input')
    return { name, controls: o.a.parts[id].nodes, display: b.length/3,
      mean_mm: +(sum / (b.length/3)).toFixed(3), peak_mm: +max.toFixed(3) }
  }))
  // The JS driver checks 9 pairs on the current pose. The browser's Pause &
  // Inspect additionally tests 4 pairs against the full reconstructed form.
  const rows = o.probe().rows
  console.log('Current pose only, intersection pairs by layer:',
    rows.map(r => names[r.i] + '/' + names[r.j] + '=' + r.n).join(' '))
  if (args.length) saveObj(args[1], [after, ...[0,1,2,3,4,6,8].map(id => layer(o, id))])
}
main().catch(error => { console.error(error.message); process.exitCode = 1 })
