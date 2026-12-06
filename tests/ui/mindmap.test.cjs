const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { JSDOM } = require('jsdom');
const root = path.resolve(__dirname, '../..');
const script = fs.readFileSync(path.join(root, 'static/js/mindmap.js'), 'utf8');
const html = execFileSync(process.env.PYTHON || 'python3', ['-c', `
from flask import render_template
from app import app
from knowledge_map import catalog_with_practice
from learning.mindmap import build_mindmap
catalog = catalog_with_practice([])
selected = next(c for c in catalog if c['id'] == 'ch01')
with app.test_request_context('/chapters/ch01'):
    print(render_template('learning.html', chapters=catalog, selected=selected, q='', slides=False, mindmap=build_mindmap(selected)))
`], { cwd: root, encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
function start() {
  const dom = new JSDOM(html, { url: 'http://localhost/chapters/ch01', runScripts: 'outside-only' });
  const { window } = dom;
  const view = window.document.querySelector('.map-viewport');
  Object.defineProperty(view, 'clientWidth', { value: 1200 });
  window.requestAnimationFrame = (callback) => callback();
  window.HTMLElement.prototype.scrollIntoView = function () {};
  window.eval(script);
  return { dom, window, doc: window.document };
}

test('real chapter map has all seven topics, only explanation anchors, and no practice links', () => {
  const ui = start();
  const links = [...ui.doc.querySelectorAll('.mind-tree a')];
  assert.deepEqual([...new Set(links.map((a) => a.getAttribute('href')))].sort(), Array.from({ length: 7 }, (_, i) => '#ch01-k0' + (i + 1)));
  assert.equal(ui.doc.querySelectorAll('.mind-tree .practice-link').length, 0);
  assert.ok(links.every((a) => a.getAttribute('href').startsWith('#')));
  assert.equal(ui.doc.querySelectorAll('.point-card').length, 7);
  ui.dom.window.close();
});

test('collapse, keyboard expansion, zoom and fit work on the rendered SVG', () => {
  const ui = start(); const { doc, window } = ui;
  const branches = [...doc.querySelectorAll('.map-branch')];
  doc.querySelector('#collapse-all').click();
  assert.ok(branches.every((b) => b.querySelector('.map-leaves').hasAttribute('hidden')));
  const toggle = branches[0].querySelector('[role=button]');
  toggle.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
  assert.equal(toggle.getAttribute('aria-expanded'), 'true');
  assert.equal(branches[0].querySelector('.map-leaves').hasAttribute('hidden'), false);
  doc.querySelector('#expand-all').click();
  assert.ok(branches.every((b) => !b.querySelector('.map-leaves').hasAttribute('hidden')));
  const initial = parseFloat(doc.querySelector('.mind-tree').style.width);
  doc.querySelector('#zoom-in').click();
  assert.ok(parseFloat(doc.querySelector('.mind-tree').style.width) > initial);
  doc.querySelector('#fit-map').click();
  assert.equal(parseFloat(doc.querySelector('.mind-tree').style.width), 1200);
  assert.equal(doc.querySelector('#zoom-label').textContent, '83%');
  ui.dom.window.close();
});

test('result anchors reveal the correct branch and focus the explanation below the map', () => {
  const ui = start(); const { doc, window } = ui;
  doc.querySelector('#collapse-all').click();
  window.history.replaceState(null, '', '#ch01-k04');
  window.dispatchEvent(new window.HashChangeEvent('hashchange'));
  const node = doc.querySelector('.map-node[data-point-id=ch01-k04]');
  assert.equal(node.getAttribute('aria-current'), 'true');
  assert.equal(node.closest('.map-branch').querySelector('.map-leaves').hasAttribute('hidden'), false);
  assert.equal(doc.activeElement.id, 'ch01-k04');
  ui.dom.window.close();
});
