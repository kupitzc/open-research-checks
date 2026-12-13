export function cents(value) {
  const text = String(value).trim();
  if (!/^\d{1,7}(\.\d{1,2})?$/.test(text))
    throw new Error('Enter a USD amount with up to two decimal places.');
  const [d, f = ''] = text.split('.');
  const result = Number(d) * 100 + Number(f.padEnd(2, '0'));
  if (result > 100000000) throw new Error('The maximum supported amount is $1,000,000.');
  return result;
}
export const money = (n) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(n / 100);
export const dayNames = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export function destination(raw) {
  const value = raw.trim();
  if (!value) return '';
  const valid =
    /^https:\/\/(?:paypal\.me\/[a-zA-Z0-9]{1,20}|cash\.app\/(?:\$[a-zA-Z0-9_]{1,32}|request\/[a-zA-Z0-9_-]{1,180}))\/?$/;
  if (!valid.test(value))
    throw new Error(
      'Paste a full HTTPS PayPal.Me profile or a Cash App recipient or request link.',
    );
  return value.replace(/\/$/, '');
}
export function paymentUrl(raw, amount) {
  const base = destination(raw);
  if (!Number.isSafeInteger(amount) || amount <= 0 || amount > 100000000)
    throw new Error('Invalid reward amount.');
  return base.startsWith('https://paypal.me/')
    ? base + '/' + (amount / 100).toFixed(2) + 'USD'
    : base;
}
export function planned(day, weekdays) {
  return weekdays.includes(new Date(day + 'T12:00:00Z').getUTCDay() || 7);
}
export function achieved(g, e) {
  return e.result === 'met' || (e.result === 'session' && e.minutes >= g.target);
}
export function progress(g) {
  const stop = g.today < g.ends ? g.today : g.ends;
  let due = 0;
  for (
    let t = Date.parse(g.starts + 'T12:00:00Z');
    t <= Date.parse(stop + 'T12:00:00Z');
    t += 86400000
  )
    if (g.weekdays.includes(new Date(t).getUTCDay() || 7)) due++;
  const scheduled = g.events.filter((e) => e.day <= stop && planned(e.day, g.weekdays));
  return {
    due,
    reported: scheduled.length,
    wins: g.events.filter((e) => achieved(g, e)).length,
    minutes: g.events.reduce((s, e) => s + e.minutes, 0),
  };
}
export function shiftDay(day, n) {
  return new Date(Date.parse(day + 'T12:00:00Z') + n * 86400000).toISOString().slice(0, 10);
}
export function calendarDay(zone = new Intl.DateTimeFormat().resolvedOptions().timeZone) {
  return new Intl.DateTimeFormat('sv-SE', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
}
