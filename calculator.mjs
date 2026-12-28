// Exact decimal parsing and integer kopecks keep the tier boundaries and the
// displayed gross - tax = net identity independent of binary rounding.
export const DEFAULT_TAX = '23';

export const BONUS_TIERS = Object.freeze([
  Object.freeze({ tier: 0, rate: 0 }),
  Object.freeze({ tier: 95, rate: 3 }),
  Object.freeze({ tier: 96, rate: 6 }),
  Object.freeze({ tier: 97, rate: 9 }),
  Object.freeze({ tier: 98, rate: 12 }),
  Object.freeze({ tier: 100, rate: 15 }),
]);

const limits = { salary: 1_000_000_000n, tax: 100n, otc: 100n, iw: 100n };
const numericSyntax = /^(\d+|\d{1,3}(?: \d{3})+)(?:[.,](\d+))?$/;
const moneyFormatter = new Intl.NumberFormat('uk-UA', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

function parseDecimal(raw, field) {
  if (raw == null) return {};
  // Browser controls supply strings. Do not coerce booleans, arrays, or objects.
  if (typeof raw !== 'string') return { error: 'format' };
  const cleaned = raw.trim().replace(/[\u00a0\u202f]/g, ' ');
  if (!cleaned) return {};
  // Keep pastes bounded before building a decimal denominator.
  if (cleaned.length > 128) return { error: 'format' };
  const match = numericSyntax.exec(cleaned);
  if (!match) return { error: 'format' };
  const whole = match[1].replace(/ /g, '');
  const fractional = match[2] ?? '';
  if (field === 'salary' && fractional.length > 2) return { error: 'precision' };
  const denom = 10n ** BigInt(fractional.length);
  const units = BigInt(whole + fractional);
  if ((field === 'salary' && units === 0n) || units > limits[field] * denom) {
    return { error: 'range' };
  }
  return { value: { units, denom, text: fractional ? whole + '.' + fractional : whole } };
}

function lineRate(value) {
  if (!value) return null;
  const rule = BONUS_TIERS.findLast(({ tier }) => value.units >= BigInt(tier) * value.denom);
  return {
    // The original validated input supplies the factual display (0–100%).
    performance: Number(value.text),
    rate: rule.rate,
    tier: rule.tier,
  };
}

function roundHalfUp(numerator, denominator) {
  return (numerator * 2n + denominator) / (denominator * 2n);
}

function totalMoney(salary, tax, otcRate, iwRate) {
  const salaryKop = salary.units * 100n / salary.denom;
  const otcBase = salaryKop * BigInt(otcRate);
  const iwBase = salaryKop * BigInt(iwRate);
  const grossKop = roundHalfUp(otcBase + iwBase, 100n);
  const taxKop = roundHalfUp(grossKop * tax.units, tax.denom * 100n);

  // Round the combined gross once. If the line subtotals are ever shown, assign
  // residual kopecks by largest remainder (OTC first on ties) so they sum to it.
  let grossOTCKop = otcBase / 100n;
  let grossIWKop = iwBase / 100n;
  const remainder = grossKop - grossOTCKop - grossIWKop;
  if (remainder === 2n) {
    grossOTCKop += 1n;
    grossIWKop += 1n;
  } else if (remainder === 1n) {
    if (otcBase % 100n >= iwBase % 100n) grossOTCKop += 1n;
    else grossIWKop += 1n;
  }

  return {
    grossKop: Number(grossKop),
    taxKop: Number(taxKop),
    netKop: Number(grossKop - taxKop),
    rate: otcRate + iwRate,
    grossOTCKop: Number(grossOTCKop),
    grossIWKop: Number(grossIWKop),
  };
}

/**
 * Estimates an independently earned OTC + IW bonus. Inputs are raw form strings.
 * A missing or invalid field always suppresses totals; valid line tiers can still
 * be displayed. Rounded estimates are not payroll rules.
 */
export function calculateBonus({ salary, tax, otc, iw } = {}) {
  const fields = { salary, tax, otc, iw };
  const errors = {};
  const values = {};
  for (const [field, raw] of Object.entries(fields)) {
    const parsed = parseDecimal(raw, field);
    if (parsed.error) errors[field] = parsed.error;
    values[field] = parsed.value;
  }
  const lines = { otc: lineRate(values.otc), iw: lineRate(values.iw) };
  if (Object.keys(errors).length) return { status: 'invalid', errors, lines, totals: null };
  if (!values.salary || !values.tax || !lines.otc || !lines.iw) {
    return { status: 'incomplete', errors, lines, totals: null };
  }
  const totals = totalMoney(values.salary, values.tax, lines.otc.rate, lines.iw.rate);
  return { status: 'ready', errors, lines, totals };
}

export function formatMoneyKop(kopecks) {
  return Number.isSafeInteger(kopecks) ? moneyFormatter.format(kopecks / 100) : '—';
}
