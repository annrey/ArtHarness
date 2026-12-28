import test from 'node:test';
import assert from 'node:assert/strict';
import {
  computeCiede2000,
  computeCiede2000FromLab,
  hexToLab,
  isValidHex,
  normalizeHex,
} from './colorScience';

test('hex helpers validate and normalize correctly', () => {
  assert.equal(isValidHex('#3a424a'), true);
  assert.equal(isValidHex('#fff'), true);
  assert.equal(isValidHex('123456'), false);
  assert.equal(isValidHex(''), false);
  assert.equal(normalizeHex('#abc'), '#AABBCC');
  assert.equal(normalizeHex('invalid'), '#000000');
});

test('computeCiede2000FromLab matches Sharma et al. (2005) ground-truth pairs', () => {
  const cases: {
    name: string;
    a: { L: number; a: number; b: number };
    b: { L: number; a: number; b: number };
    expected: number;
  }[] = [
    {
      name: 'Pair 1',
      a: { L: 50.0, a: 2.6772, b: -79.7751 },
      b: { L: 50.0, a: 0.0, b: -82.7485 },
      expected: 2.0425,
    },
    {
      name: 'Pair 2',
      a: { L: 50.0, a: 3.1571, b: -77.2803 },
      b: { L: 50.0, a: 0.0, b: -82.7485 },
      expected: 2.8615,
    },
    {
      name: 'Pair 3',
      a: { L: 50.0, a: 2.8361, b: -74.02 },
      b: { L: 50.0, a: 0.0, b: -82.7485 },
      expected: 3.4412,
    },
    {
      name: 'Pair 4 (hue wrap-around)',
      a: { L: 50.0, a: -1.3802, b: -84.2814 },
      b: { L: 50.0, a: 0.0, b: -82.7485 },
      expected: 1.0,
    },
    {
      name: 'Pair 19 (achromatic identical)',
      a: { L: 50.0, a: 0.0, b: 0.0 },
      b: { L: 50.0, a: 0.0, b: 0.0 },
      expected: 0.0,
    },
  ];

  for (const c of cases) {
    const actual = computeCiede2000FromLab(c.a, c.b);
    const err = Math.abs(actual - c.expected);
    assert.ok(
      err <= 0.0002,
      `${c.name}: expected ${c.expected}, got ${actual.toFixed(6)} (err=${err.toFixed(6)})`
    );
  }
});

test('hexToLab and computeCiede2000 handle black, white, and identical colors', () => {
  const black = hexToLab('#000000');
  const white = hexToLab('#FFFFFF');

  assert.ok(Math.abs(black.L) < 0.01);
  assert.ok(Math.abs(white.L - 100) < 0.01);
  assert.ok(Math.abs(white.a) < 0.05);
  assert.ok(Math.abs(white.b) < 0.05);

  assert.equal(computeCiede2000('#3A424A', '#3A424A'), 0);
  assert.ok(computeCiede2000('#000000', '#FFFFFF') >= 99);
});
