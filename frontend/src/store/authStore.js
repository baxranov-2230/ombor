/**
 * Seans holati: kim kirgan, qaysi do'kon, nima qila oladi.
 *
 * Zustand tanlandi (Context emas): kassa ekrani tez-tez qayta
 * chiziladi, va Context'dagi har bir o'zgarish butun daraxtni qayta
 * chizishga majbur qilardi.
 */
import { create } from 'zustand';

import { authApi, tokenStore } from '../api';

const useAuthStore = create((set, get) => ({
  user: null,
  store: null,
  // `loading` — ilova ishga tushayotganda tokenni tekshirish davom
  // etyapti degani. Usiz kirgan foydalanuvchi bir lahza kirish
  // ekranini ko'rib qolardi.
  loading: true,

  async bootstrap() {
    if (!tokenStore.get()) {
      set({ loading: false });
      return;
    }
    try {
      const me = await authApi.me();
      set({ user: me, store: me.store, loading: false });
    } catch {
      // Token yaroqsiz — tozalab, kirish ekraniga qaytaramiz.
      tokenStore.clear();
      set({ user: null, store: null, loading: false });
    }
  },

  async signIn(token) {
    tokenStore.set(token);
    const me = await authApi.me();
    set({ user: me, store: me.store, loading: false });
    return me;
  },

  async signOut() {
    try {
      await authApi.logout();
    } catch {
      // Server javob bermasa ham chiqamiz: foydalanuvchining maqsadi
      // seansni tugatish, va mahalliy token tozalanishi yetarli.
    }
    tokenStore.clear();
    set({ user: null, store: null, loading: false });
  },

  /** Sozlamalar o'zgarganda /auth/me ni qayta so'ramasdan yangilash. */
  patchStore(patch) {
    set((state) => ({ store: { ...state.store, ...patch } }));
  },

  patchUser(patch) {
    set((state) => ({ user: { ...state.user, ...patch } }));
  },

  /**
   * Ruxsat tekshiruvi.
   *
   * Egada har doim `true` — uning ruxsatlari umuman o'qilmaydi, xuddi
   * backenddagidek. Ikkala tomonda bir xil qoida bo'lishi muhim:
   * interfeys ko'rsatgan narsa server ham ruxsat berishi kerak.
   */
  can(code) {
    const { user } = get();
    if (!user) return false;
    // Asosiy admin kassa va ombor bilan ishlamaydi — uning paneli
    // alohida (Do'konlar, To'lovlar). Shu bilan barcha do'kon bo'limlari
    // unga yopiladi.
    if (user.is_superadmin) return false;
    if (user.is_owner) return true;
    return Boolean(user.permissions?.[code]);
  },

  /** Ro'yxatdagi ruxsatlardan BITTASI bo'lsa yetarli. */
  canAny(...codes) {
    return codes.some((code) => get().can(code));
  },
}));

export default useAuthStore;
