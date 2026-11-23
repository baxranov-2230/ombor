/**
 * Ovozli kiritish tili — bittalik qidiruv va ro'yxatni aytish uchun umumiy.
 *
 * Interfeys tilidan alohida: rus tilidagi interfeysda ishlaydigan kassir
 * tovarni o'zbekcha aytishi mumkin (va aksincha).
 */
import { create } from 'zustand';

import { getStoredLang } from '../i18n';

const LANG_KEY = 'ombor_voice_lang';

export const VOICE_LANGS = { uz: 'uz-UZ', ru: 'ru-RU' };

function readLang() {
  try {
    const saved = localStorage.getItem(LANG_KEY);
    if (saved in VOICE_LANGS) return saved;
  } catch {
    /* privat rejim */
  }
  return getStoredLang() === 'ru' ? 'ru' : 'uz';
}

const useVoiceStore = create((set) => ({
  lang: readLang(),

  toggleLang() {
    set((state) => {
      const lang = state.lang === 'uz' ? 'ru' : 'uz';
      try {
        localStorage.setItem(LANG_KEY, lang);
      } catch {
        /* privat rejim */
      }
      return { lang };
    });
  },
}));

export default useVoiceStore;
