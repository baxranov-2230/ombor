/**
 * Ikki til: o'zbek (asosiy) va rus.
 *
 * Tarjimalar bitta faylda saqlanadi — ular ikkitagina va yonma-yon
 * turgani uchun yangi kalit qo'shganda ikkinchisini unutish qiyin.
 * Uchinchi til qo'shilsa, bu faylni bo'lish kerak bo'ladi.
 */
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import uz from './uz.json';
import ru from './ru.json';

// Til tanlovi kirishdan OLDIN ham kerak: rus tilida o'qimaydigan odam
// o'zbekcha kirish ekranini ko'rishi kerak, sozlamalarga esa faqat
// kirgandan keyin tushadi.
const STORAGE_KEY = 'ombor_lang';

export function getStoredLang() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === 'uz' || saved === 'ru') return saved;
  } catch {
    /* privat rejim */
  }
  // Brauzer tili rus bo'lsa — ruscha, qolgan hamma holatda o'zbekcha.
  const browser = (navigator.language || '').slice(0, 2).toLowerCase();
  return browser === 'ru' ? 'ru' : 'uz';
}

export function setStoredLang(lang) {
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* privat rejim */
  }
  i18n.changeLanguage(lang);
}

i18n.use(initReactI18next).init({
  resources: {
    uz: { translation: uz },
    ru: { translation: ru },
  },
  lng: getStoredLang(),
  fallbackLng: 'uz',
  interpolation: {
    // React o'zi ekranlaydi — i18next ikkinchi marta ekranlasa,
    // apostrofli o'zbekcha so'zlar ("do&#39;kon") buzilib chiqadi.
    escapeValue: false,
  },
});

export default i18n;
