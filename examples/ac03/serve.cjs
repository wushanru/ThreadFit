// Serve only the verified sample on loopback. Ctrl+C stops the server.
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const http = require('node:http')
const { verify, folder } = require('./sample.cjs')
const { files } = verify()
const port = Number(process.argv[2] ?? 0)
const server = http.createServer((req, res) => {
  const route = req.url.split('?')[0]
  const name = route === '/' ? 'run.html' : route.slice(1)
  if (req.headers.host !== '127.0.0.1:' + server.address().port ||
      !['GET','HEAD'].includes(req.method) ||
      (name !== 'run.html' && !files.has(name))) {
    res.writeHead(404).end()
    return
  }
  const file = path.join(folder, name)
  fs.stat(file, (err, st) => {
    if (err) return res.writeHead(404).end()
    res.writeHead(200, {
      'Content-Type': name === 'run.html' ? 'text/html; charset=utf-8' : 'application/octet-stream',
      'Content-Length': st.size,
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store'
    })
    if (req.method === 'HEAD') return res.end()
    const stream = fs.createReadStream(file)
    stream.on('error', () => res.destroy())
    res.on('close', () => stream.destroy())
    stream.pipe(res)
  })
})
server.listen(port, '127.0.0.1', () =>
  console.log('http://127.0.0.1:' + server.address().port + '/   (Ctrl+C to stop)'))
