// Compare archived decimals before rounding them for a graph or label.
((root, make) => {
  if (typeof module === 'object' && module.exports) module.exports = make();
  else root.NgramPair = make();
})(globalThis, () => {
  'use strict';
  const forms = Object.freeze([0, 1]);

  function decimal(text) {
    if (text === null || text === '') return null;
    const match = typeof text === 'string' && /^(\d*)(?:\.(\d*))?(?:e([+-]?\d+))?$/i.exec(text);
    if (!match || !(match[1] || match[2]) || Math.abs(Number(match[3] || 0)) > 300) {
      throw new TypeError('Invalid archived decimal fraction');
    }
    const whole = match[1];
    const rawDigits = whole + (match[2] || '');
    const first = rawDigits.search(/[1-9]/);
    if (first < 0) return { value: 0, digits: '', position: 0, display: '0' };
    const digits = rawDigits.slice(first).replace(/0+$/, '');
    const position = whole.length + Number(match[3] || 0) - first;
    if (position > 1 || (position === 1 && digits !== '1')) throw new RangeError('Fraction exceeds one');
    const point = position + 6;
    let display;
    if (point <= 0) display = '0.' + '0'.repeat(-point) + digits;
    else if (point >= digits.length) display = digits + '0'.repeat(point - digits.length);
    else display = digits.slice(0, point) + '.' + digits.slice(point);
    return { value: Number(text) * 1e6, digits, position, display };
  }

  function strictOrder(values) {
    const [a, b] = values;
    if (!a?.digits || !b?.digits) return [];
    if (a.position !== b.position) return a.position > b.position ? forms : [1, 0];
    if (a.digits === b.digits) return [];
    return a.digits > b.digits ? forms : [1, 0];
  }

  return Object.freeze({ decimal, strictOrder });
});
