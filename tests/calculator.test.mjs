import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BONUS_TIERS, DEFAULT_TAX, calculateBonus, formatMoneyKop } from '../calculator.mjs';

const base = { salary: '10 000', tax: DEFAULT_TAX, otc: '99,99', iw: '100' };
const calc = (changes = {}) => calculateBonus({ ...base, ...changes });

for (const [performance, tier, rate] of [
  ['0', 0, 0],
  ['94.99', 0, 0],
  ['94.9999999999999999999', 0, 0],
  ['95', 95, 3],
  ['95.99', 95, 3],
  ['96', 96, 6],
  ['97', 97, 9],
  ['98', 98, 12],
  ['99', 98, 12],
  ['99.99', 98, 12],
  ['99.9999999999999999999', 98, 12],
  ['100', 100, 15],
  ['100,00', 100, 15],
  ['100.0000000000000000000', 100, 15],
]) {
  test(`threshold ${performance} → tier ${tier}, rate ${rate}`, () => {
    const value = calc({ otc: performance, iw: performance });
    assert.equal(value.status, 'ready');
    for (const line of Object.values(value.lines)) {
      assert.equal(line.tier, tier);
      assert.equal(line.rate, rate);
    }
    assert.equal(value.totals.rate, 2 * rate);
  });
}

test('one ordered, immutable source of lens tiers', () => {
  assert.deepEqual(BONUS_TIERS.map(({ tier }) => tier), [0, 95, 96, 97, 98, 100]);
  assert.ok(Object.isFrozen(BONUS_TIERS));
  assert.ok(BONUS_TIERS.every(Object.isFrozen));
});

test('independent OTC and IW: 12% + 15% and 23% withholding', () => {
  assert.equal(DEFAULT_TAX, '23');
  const result = calc();
  assert.deepEqual(result.totals, {
    grossKop: 270000, taxKop: 62100, netKop: 207900, rate: 27,
    grossOTCKop: 120000, grossIWKop: 150000,
  });
  assert.equal(result.lines.otc.performance, 99.99);
});

test('one eligible line is not averaged across both lines', () => {
  const result = calc({ otc: '0', iw: '100' });
  assert.equal(result.lines.iw.performance, 100);
  assert.equal(result.totals.rate, 15);
  assert.equal(result.totals.grossOTCKop, 0);
  assert.equal(result.totals.netKop, 115500);
});

test('two fully earned lines reach 30% at the exact 100% input ceiling', () => {
  const result = calc({ otc: '100', iw: '100,00' });
  assert.equal(result.lines.otc.performance, 100);
  assert.equal(result.lines.iw.performance, 100);
  assert.equal(result.totals.rate, 30);
  assert.equal(result.totals.grossKop, 300000);
});

test('explicit zero plan is valid and distinct from blank', () => {
  assert.equal(calc({ otc: '0', iw: '0' }).totals.netKop, 0);
  const result = calc({ otc: '', iw: '0' });
  assert.equal(result.status, 'incomplete');
  assert.equal(result.lines.otc, null);
  assert.deepEqual(result.lines.iw, { performance: 0, rate: 0, tier: 0 });
  assert.equal(result.totals, null);
});

test('each omitted input independently suppresses totals', () => {
  for (const field of Object.keys(base)) {
    const result = calc({ [field]: ' \u00a0' });
    assert.equal(result.status, 'incomplete');
    assert.equal(result.totals, null);
    assert.deepEqual(result.errors, {});
  }
});

test('invalid typing never retains totals from a valid result', () => {
  assert.ok(calc().totals);
  assert.deepEqual(calc({ salary: '98zzz', otc: '98,' }).errors, { salary: 'format', otc: 'format' });
  assert.equal(calc({ salary: '98zzz' }).totals, null);
  assert.equal(calc({ otc: '' }).totals, null);
  assert.ok(calc().totals);
});

test('strict numeric syntax rejects grouping, partial, or nondecimal input', () => {
  for (const value of ['1 00', '10  000', '10\t000', '1.000.000', '1,000.12',
    '98abc', '-1', '+1', '3e4', '0x12', 'Infinity', 'NaN', '1% ', true, 123, {},
    '9'.repeat(129)]) {
    assert.equal(calc({ otc: value }).status, 'invalid', String(value));
  }
  assert.equal(calc({ salary: '100,000' }).errors.salary, 'precision');
  assert.equal(calc({ salary: '100.000' }).errors.salary, 'precision');
});

test('localized decimals and valid grouping accepted, including iOS spaces', () => {
  for (const salary of ['38 600,00', '38\u00a0600.00', ' 38\u202f600,00 ', '38600']) {
    const result = calc({ salary, tax: '23,0', otc: '100.00', iw: '98,0' });
    assert.equal(result.totals.netKop, 802494, salary);
    assert.equal(result.totals.grossKop, 1042200, salary);
    assert.equal(result.totals.taxKop, 239706, salary);
  }
});

test('range constraints: positive salary, tax ≤100, each plan strictly 0–100 inclusive', () => {
  for (const [field, value] of [['salary', '0'], ['salary', '1000000000.01'],
    ['tax', '100.00000000000000000001'], ['otc', '100.0001'], ['iw', '1000']]) {
    assert.deepEqual(calc({ [field]: value }).errors, { [field]: 'range' });
  }
  assert.equal(calc({ salary: '1\u202f000\u202f000\u202f000', otc: '100' }).totals.grossKop, 30_000_000_000);
  assert.equal(calc({ salary: '0,01', otc: '0', iw: '0' }).totals.grossKop, 0);
});


test('every over-100 decimal is invalid for either plan without clamping or stale totals', () => {
  for (const field of ['otc','iw']) {
    const other = field === 'otc' ? 'iw' : 'otc';
    for (const raw of ['100.01','100,01','100.00000000000000000001','101','105','569','999','1 000']) {
      const result = calc({ [field]:raw,[other]:'99,99' });
      assert.equal(result.status,'invalid',field+' '+raw);
      assert.deepEqual(result.errors,{[field]:'range'});
      assert.equal(result.lines[field],null);
      assert.deepEqual(result.lines[other],{performance:99.99,rate:12,tier:98});
      assert.equal(result.totals,null);
    }
    const fixed=calc({ [field]:'100,00',[other]:'100' });
    assert.equal(fixed.status,'ready');
    assert.equal(fixed.lines[field].performance,100);
    assert.equal(fixed.totals.rate,30);
  }
  const both=calc({otc:'105',iw:'569'});
  assert.deepEqual(both.errors,{otc:'range',iw:'range'});
  assert.deepEqual(both.lines,{otc:null,iw:null});
  assert.equal(both.totals,null);
});

test('zero, full and fractional tax, with exact half-up kopeck rounding', () => {
  assert.equal(calc({ tax: '0' }).totals.netKop, 270000);
  assert.equal(calc({ tax: '100' }).totals.netKop, 0);
  const result = calc({ salary: '0,20', otc: '100', iw: '0', tax: '50' });
  assert.equal(result.totals.grossKop, 3);
  assert.equal(result.totals.taxKop, 2);
  assert.equal(result.totals.netKop, 1);
  assert.equal(calc({ salary: '0,20', otc: '100', iw: '0', tax: '49,999' }).totals.netKop, 2);
});

test('combined gross rounds once; independent contributions reconcile to it', () => {
  const result = calc({ salary: '0,05', otc: '96', iw: '98', tax: '0' });
  assert.equal(result.totals.grossKop, 1);
  assert.equal(result.totals.grossOTCKop, 0);
  assert.equal(result.totals.grossIWKop, 1);
  for (let cents = 1; cents <= 100; cents++) {
    for (const p1 of ['0','95','96','97','98','100']) {
      for (const p2 of ['0','95','96','97','98','100']) {
        const { totals: t } = calc({ salary: (cents / 100).toFixed(2), otc: p1, iw: p2 });
        assert.equal(t.grossOTCKop + t.grossIWKop, t.grossKop);
        assert.equal(t.grossKop - t.taxKop, t.netKop);
      }
    }
  }
});

test('currency formatting uses localized two-decimal digits without a unit', () => {
  assert.equal(formatMoneyKop(802494).replace(/\s/g, ' '), '8 024,94');
  assert.equal(formatMoneyKop(0), '0,00');
  assert.equal(formatMoneyKop(null), '—');
});


test('large salaries retain exact kopecks up to the technical guard', () => {
  for (const [salary,gross,tax,net] of [
    ['100000',3000000,690000,2310000],
    ['1000000',30000000,6900000,23100000],
    ['123456789.01',3703703670,851851844,2851851826],
    ['1000000000,00',30000000000,6900000000,23100000000],
  ]) {
    const r=calc({salary,tax:'23',otc:'100',iw:'100'});
    assert.equal(r.status,'ready',salary);
    assert.equal(r.totals.grossKop,gross,salary);
    assert.equal(r.totals.taxKop,tax,salary);
    assert.equal(r.totals.netKop,net,salary);
  }
  assert.equal(calc({salary:'1000000000.01'}).totals,null);
  assert.equal(calc({salary:'1000000000.001'}).errors.salary,'precision');
});
