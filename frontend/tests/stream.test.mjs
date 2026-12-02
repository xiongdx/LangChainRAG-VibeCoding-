import test from 'node:test';
import assert from 'node:assert/strict';
import { createSseParser } from '../src/stream.ts';

test('parses events when event and data lines cross network chunks', () => {
  const events = [];
  const parser = createSseParser((event, data) => events.push([event, data]));
  parser.push('event: token\n');
  parser.push('data: {"token":"你好"}\n\nevent: meta');
  parser.push('data\ndata: {"refused":true}\n\n');
  assert.deepEqual(events, [
    ['token', { token: '你好' }],
    ['metadata', { refused: true }],
  ]);
});

test('reports malformed JSON without dropping a later event', () => {
  const events = [];
  const errors = [];
  const parser = createSseParser((event, data) => events.push([event, data]), (error) => errors.push(error));
  parser.push('event: token\ndata: nope\n\nevent: done\ndata: {"refused":false}\n\n');
  assert.equal(errors.length, 1);
  assert.deepEqual(events, [['done', { refused: false }]]);
});
