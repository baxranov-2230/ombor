/**
 * Sonlar, sanalar va pulni ko'rsatish.
 *
 * Kassada raqamlar eng ko'p o'qiladigan narsa, shuning uchun ularning
 * ko'rinishi bitta joyda belgilanadi: mingliklar ajratilgan, ortiqcha
 * nol yo'q, valyuta bir xil.
 */

/**
 * Pul summasi: 1234567.5 → "1 234 568".
 *
 * Tiyinlar YASHIRILADI, agar ular nol bo'lsa. So'm bilan ishlaydigan
 * do'konda ".00" har bir raqamni uzaytiradi va hech qanday ma'no
 * qo'shmaydi; kasr qismi bo'lsa esa ko'rsatiladi.
 */
export function money(value, { decimals = null } = {}) {
  const n = Number(value) || 0;
  const fraction = decimals ?? (Number.isInteger(n) ? 0 : 2);
  return n.toLocaleString('ru-RU', {
    minimumFractionDigits: fraction,
    maximumFractionDigits: fraction,
  });
}

/** Valyuta bilan: "1 234 568 so'm". */
export function moneyWith(value, currency = 'UZS') {
  const symbols = { UZS: "so'm", RUB: '₽', USD: '$', KZT: '₸', KGS: 'сом', TJS: 'сом' };
  return `${money(value)} ${symbols[currency] || currency}`;
}

/**
 * Miqdor: 5.000 → "5", 1.500 → "1.5".
 *
 * Backend miqdorni uch xonali kasr bilan qaytaradi (kg uchun kerak),
 * lekin "5.000 dona" o'qishga noqulay.
 */
export function qty(value) {
  const n = Number(value) || 0;
  if (Number.isInteger(n)) return String(n);
  return String(parseFloat(n.toFixed(3)));
}

/** Foiz: 12.5 → "12.5%". */
export function percent(value, decimals = 1) {
  const n = Number(value) || 0;
  return `${parseFloat(n.toFixed(decimals))}%`;
}

const pad = (n) => String(n).padStart(2, '0');

/** "27.08.2026" */
export function formatDate(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()}`;
}

/** "27.08.2026 14:32" */
export function formatDateTime(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  return `${formatDate(value)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** "14:32" */
export function formatTime(value) {
  if (!value) return '—';
  const d = new Date(value);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** ISO sana (`YYYY-MM-DD`) — API parametrlari uchun. */
export function isoDate(date) {
  const d = date instanceof Date ? date : new Date(date);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/**
 * "Bugun", "Kecha" yoki sana.
 *
 * Ro'yxatlarda oxirgi kunlar tez-tez uchraydi va "27.08.2026" ni
 * bugungi sana bilan solishtirib o'tirish o'quvchining ishi emas.
 */
export function relativeDate(value, t) {
  if (!value) return '—';
  const d = new Date(value);
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);

  const same = (a, b) => isoDate(a) === isoDate(b);
  if (same(d, today)) return t ? t('stats.today') : 'Bugun';
  if (same(d, yesterday)) return t ? t('stats.yesterday') : 'Kecha';
  return formatDate(value);
}

/**
 * Davr chegaralari — statistika filtri uchun.
 *
 * Bugungi kun HAR DOIM oxirgi sana: kelajakdagi savdo bo'lmaydi, va
 * "oy" deganda joriy oyning boshidan bugungacha tushuniladi.
 */
export function periodRange(period) {
  const to = new Date();
  const from = new Date();

  switch (period) {
    case 'today':
      break;
    case 'yesterday':
      from.setDate(from.getDate() - 1);
      to.setDate(to.getDate() - 1);
      break;
    case 'week':
      from.setDate(from.getDate() - 6);
      break;
    case 'month':
      from.setDate(1);
      break;
    case 'quarter':
      from.setMonth(Math.floor(from.getMonth() / 3) * 3, 1);
      break;
    case 'year':
      from.setMonth(0, 1);
      break;
    default:
      from.setDate(from.getDate() - 29);
  }

  return { date_from: isoDate(from), date_to: isoDate(to) };
}

/** Bosh harflar — avatar uchun: "Ahror Testov" → "AT". */
export function initials(name) {
  return (name || '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('');
}
