const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { groups, scenes, rescues } = require('../calle/scenes.js');
const audio = name => path.join(__dirname, '../calle/audio', name + '.mp3');

test('cada escena está completa y pertenece a un grupo', () => {
  assert.equal(new Set(scenes.map(s => s.id)).size, scenes.length);
  for (const s of scenes) {
    assert.ok(groups.some(g => g.id === s.group), s.id);
    for (const key of ['where', 'en', 'es', 'sound', 'tip', 'reply', 'replyEs']) assert.ok(s[key]?.trim(), `${s.id}: ${key}`);
    assert.equal(new Set([s.es, ...s.wrong]).size, 3, `${s.id}: opciones repetidas`);
    assert.notEqual(s.voices[0], s.voices[1], `${s.id}: el repaso debe usar otra voz`);
  }
});

test('existe el audio de cada escena, cada frase para volver y el murmullo', () => {
  const names = scenes.flatMap(s => ['a', 'b', 'r'].map(k => `${s.id}-${k}`)).concat(rescues.map(r => r.id), 'crowd');
  for (const name of names) assert.ok(fs.statSync(audio(name)).size > 2000, name);
});
