import test from 'node:test';
import assert from 'node:assert/strict';
import {
  cents,
  destination,
  paymentUrl,
  progress,
  planned,
  shiftDay,
  calendarDay,
} from '../src/rules.mjs';
test('USD boundaries and direct recipient destinations', () => {
  assert.equal(cents('0.01'), 1);
  assert.equal(cents('1000000.00'), 100000000);
  for (const n of ['-1', '2.300', '12e2', '1000000.01']) assert.throws(() => cents(n));
  assert.equal(
    paymentUrl('https://paypal.me/Person42/', 1001),
    'https://paypal.me/Person42/10.01USD',
  );
  for (const url of ['https://cash.app/$Person42', 'https://cash.app/request/abc_X-12'])
    assert.equal(paymentUrl(url, 1001), url);
  for (const u of [
    'https://paypal.me.example.org/Name',
    'http://paypal.me/Name',
    'https://user@cash.app/$One',
    'https://cash.app/redirect?url=x',
    'https://paypal.me/Name/20',
    'https://cash.app/request/a#private',
    'https://cash.app:443/$Name',
    'https://cash.app/request/%2f',
  ])
    assert.throws(() => destination(u));
});
test('scheduled coverage, unknown days, rest days and durable achievements', () => {
  const g = {
    starts: '2026-11-29',
    ends: '2026-12-27',
    today: '2026-12-02',
    weekdays: [1, 2, 3],
    target: 20,
    events: [
      { day: '2026-11-30', result: 'session', minutes: 24 },
      { day: '2026-12-01', result: 'pause', minutes: 0 },
      { day: '2026-11-29', result: 'rest', minutes: 0 },
    ],
  };
  assert.deepEqual(progress(g), { wins: 1, minutes: 24, due: 3, reported: 2 });
  assert.equal(planned('2026-11-29', g.weekdays), false);
  assert.equal(shiftDay('2026-03-08', 1), '2026-03-09');
  assert.match(calendarDay('America/Los_Angeles'), /^\d{4}-\d{2}-\d{2}$/);
});
