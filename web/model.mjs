export const normal=s=>s.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase();
export function match(places,query) {
  const words=normal(query).trim().split(/\s+/).filter(Boolean);
  return places.filter(([,label])=>words.every(w=>normal(label).includes(w)));
}
export function difference(a,b) {return Number.isFinite(a)&&Number.isFinite(b)?b-a:null;}

// Use a shared scale for both graphics. A missing observation is never a zero.
export function comparisonScale(a, b, unit) {
  if (!Number.isFinite(a) || !Number.isFinite(b)) return null;
  const top = Math.max(a, b, 0);
  const bottom = Math.min(a, b, 0);
  if (bottom === 0 && (unit === 'people' || unit === 'dwellings')) {
    // Twenty symbols with a round value per symbol, including a fractional last one.
    const count = 20;
    const target = Math.max(1, top / count);
    const base = 10 ** Math.floor(Math.log10(target));
    const step = [1, 2, 2.5, 5, 10].map(x => x * base).find(x => x >= target && Number.isInteger(x));
    return {count, step, shares: [a, b].map(x => x / (step * count))};
  }
  const limit = unit === '%' && bottom === 0 && top <= 100 ? 100 : top;
  const position = v => (v - bottom) / (limit - bottom || 1);
  return {bottom, limit, zero: position(0), shares: [position(a), position(b)]};
}
