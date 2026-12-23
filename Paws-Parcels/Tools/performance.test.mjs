import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cpuModel } from './performance.mjs';

test('extracts explicit chip names from renderer descriptions', () => {
  assert.equal(cpuModel('ANGLE (Apple, ANGLE Metal Renderer: Apple M2 Pro, Unspecified)'), 'Apple M2 Pro');
  assert.equal(cpuModel('AMD Ryzen 5 5600G with Radeon Graphics'), 'AMD Ryzen 5 5600G');
  assert.equal(cpuModel('Intel(R) Core(TM) i7-1165G7 CPU @ 2.80GHz'), 'Intel Core i7-1165G7');
});

test('does not turn a graphics adapter into a processor model', () => {
  for (const gpu of ['Apple GPU', 'Intel(R) Iris(R) Xe Graphics', 'AMD Radeon 780M',
    'NVIDIA GeForce RTX 5070 Laptop GPU', 'unknown']) {
    assert.equal(cpuModel(gpu), null);
  }
});
