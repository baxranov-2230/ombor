/** Interfeys holati: mavzu, til, yon menyu. */
import { create } from 'zustand';

import { setStoredLang, getStoredLang } from '../i18n';

const THEME_KEY = 'ombor_theme';

function readTheme() {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    if (['dark', 'light', 'midnight'].includes(saved)) return saved;
  } catch {
    /* privat rejim */
  }
  // Standart — qorong'u: kassa kun bo'yi ochiq turadi va yorug' fon
  // charchatadi.
  return 'dark';
}

const useUiStore = create((set) => ({
  theme: readTheme(),
  lang: getStoredLang(),
  navOpen: false,

  setTheme(theme) {
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* privat rejim */
    }
    // `index.html` dagi skript ham shu atributni o'qiydi — sahifa
    // yangilanganda mavzu chaqnamasligi uchun.
    document.documentElement.setAttribute('data-theme', theme);
    set({ theme });
  },

  setLang(lang) {
    setStoredLang(lang);
    set({ lang });
  },

  toggleNav: () => set((s) => ({ navOpen: !s.navOpen })),
  closeNav: () => set({ navOpen: false }),
}));

export default useUiStore;
