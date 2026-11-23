/**
 * Kassa uchun qisqa ovozli signallar.
 *
 * Fayl emas, Web Audio bilan sintez qilinadi: yuklab olinadigan narsa
 * yo'q va tarmoq uzilganda ham ishlaydi. Kassir ekranga qaramasdan
 * ham tovar savatga tushganini (yoki tushmaganini) eshitishi kerak.
 */

let context = null;

function tone(frequency, start, duration, volume = 0.08) {
  const osc = context.createOscillator();
  const gain = context.createGain();
  osc.type = 'sine';
  osc.frequency.value = frequency;
  // Keskin boshlanish/tugash «chiq» etib eshitiladi — yumshoq kirish va chiqish.
  gain.gain.setValueAtTime(0, start);
  gain.gain.linearRampToValueAtTime(volume, start + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
  osc.connect(gain).connect(context.destination);
  osc.start(start);
  osc.stop(start + duration + 0.02);
}

function play(notes) {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    context = context || new Ctx();
    if (context.state === 'suspended') context.resume();
    const now = context.currentTime;
    notes.forEach(([freq, offset, duration]) => tone(freq, now + offset, duration));
  } catch {
    /* ovoz — qo'shimcha qulaylik, uning xatosi savdoni to'xtatmasligi kerak */
  }
}

/** Ko'tariluvchi ikki nota — «qo'shildi». */
export const playSuccess = () => play([[880, 0, 0.12], [1320, 0.09, 0.18]]);

/** Past bitta nota — «topilmadi / xato». */
export const playError = () => play([[220, 0, 0.25]]);

/** Juda qisqa «tink» — tinglash boshlandi. */
export const playStart = () => play([[660, 0, 0.08]]);
