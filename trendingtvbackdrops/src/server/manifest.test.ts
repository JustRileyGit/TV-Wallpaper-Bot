import assert from 'node:assert/strict'
import {test} from 'node:test'
import {parseManifest} from './manifest.ts'

const H = 'justrileygit.github.io'
const ok = {
  generated: '2026-10-04',
  items: [{title: 'Movie (2026)', image: `https://${H}/tv-backdrops/a.jpg`}],
}

test('accepts valid manifest', () => {
  assert.equal(parseManifest(ok, H, 25).items.length, 1)
})
test('rejects other host', () => {
  assert.throws(() =>
    parseManifest({...ok, items: [{title: 't', image: 'https://evil.com/a.jpg'}]}, H, 25))
})
test('rejects http', () => {
  assert.throws(() =>
    parseManifest({...ok, items: [{title: 't', image: `http://${H}/a.jpg`}]}, H, 25))
})
test('rejects too many / empty', () => {
  assert.throws(() => parseManifest({...ok, items: []}, H, 25))
  assert.throws(() =>
    parseManifest({...ok, items: Array(26).fill(ok.items[0])}, H, 25))
})
test('rejects bad extension and id', () => {
  assert.throws(() =>
    parseManifest({...ok, items: [{title: 't', image: `https://${H}/a.html`}]}, H, 25))
  assert.throws(() => parseManifest({...ok, generated: 'a b'}, H, 25))
})