/**
 * HTTP mijoz.
 *
 * Ikkita narsani o'z zimmasiga oladi, shunda qolgan kod ular haqida
 * o'ylamaydi:
 *
 *  1. Har so'rovga access token va qurilma identifikatorini qo'shish.
 *  2. 401 kelganda tokenni JIMGINA yangilab, so'rovni qayta yuborish.
 *     Kassa smena davomida ochiq turadi, va token muddati tugagani
 *     uchun sotuvchini kirish ekraniga otib yuborish mumkin emas.
 */
import axios from 'axios';

const baseURL = import.meta.env.VITE_API_URL || '/rest/api/v1';

const api = axios.create({
  baseURL,
  headers: { 'Content-Type': 'application/json' },
  // httpOnly refresh cookie yuborilishi/qabul qilinishi uchun shart.
  withCredentials: true,
  // Kassa sekin internetda ishlashi mumkin, lekin cheksiz kutish ham
  // yaramaydi: sotuvchi "osilib qoldi" deb tugmani qayta bosadi.
  timeout: 30000,
});

// --- Qurilma identifikatori --------------------------------------------------
// Xodim kaliti aynan shu identifikatorga bog'lanadi. Bir marta
// generatsiya qilinadi va brauzerda qoladi — shu tufayli xodim shu
// brauzerdan qayta kira oladi, boshqasidan esa yo'q.
const DEVICE_KEY = 'ombor_device_uid';

export function deviceUid() {
  try {
    let id = localStorage.getItem(DEVICE_KEY);
    if (!id) {
      id = `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
      localStorage.setItem(DEVICE_KEY, id);
    }
    return id;
  } catch {
    // Privat rejim: har safar yangi identifikator. Xodim kaliti bunday
    // brauzerda ishlamaydi, lekin ega baribir kira oladi.
    return `web-temp-${Math.random().toString(36).slice(2, 12)}`;
  }
}

const TOKEN_KEY = 'ombor_token';

export const tokenStore = {
  get() {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set(token) {
    try {
      localStorage.setItem(TOKEN_KEY, token);
    } catch {
      /* privat rejim */
    }
  },
  clear() {
    try {
      localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* privat rejim */
    }
  },
};

// --- So'rov interceptori ------------------------------------------------------
api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  config.headers['X-Device-Uid'] = deviceUid();
  return config;
});

// --- Javob interceptori: 401 → refresh → qayta yuborish -----------------------
// Bir vaqtda BITTA refresh so'rovi ketadi. Kassa ekrani bir necha
// so'rovni parallel yuboradi (tovarlar, kategoriyalar, savat), va
// ularning hammasi bir vaqtda 401 olsa, refresh ham bir necha marta
// ketardi — server esa rotation tufayli faqat birinchisini qabul qilib,
// qolganini rad etardi va foydalanuvchi tizimdan chiqib ketardi.
let refreshing = null;
let onUnauthorized = null;

/** Seans butunlay tugaganda chaqiriladi (App shu orqali kirish ekraniga qaytaradi). */
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

async function refreshToken() {
  // Toza axios: interceptor halqasiga tushib qolmaslik uchun.
  const { data } = await axios.post(
    `${baseURL}/auth/refresh`,
    {},
    { withCredentials: true, timeout: 15000 },
  );
  return data.access_token;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const { response, config } = error;

    if (!response || response.status !== 401 || config?._retried) {
      return Promise.reject(error);
    }

    // Kirish endpointlarining o'zidagi 401 — bu haqiqiy "parol
    // noto'g'ri", uni yangilashga urinish ma'nosiz.
    if (config.url?.includes('/auth/login') || config.url?.includes('/auth/refresh')) {
      return Promise.reject(error);
    }

    config._retried = true;

    try {
      refreshing = refreshing || refreshToken();
      const token = await refreshing;
      refreshing = null;

      tokenStore.set(token);
      config.headers.Authorization = `Bearer ${token}`;
      return api(config);
    } catch (refreshError) {
      refreshing = null;
      tokenStore.clear();
      if (onUnauthorized) onUnauthorized();
      return Promise.reject(refreshError);
    }
  },
);

/**
 * Xato matnini javobdan ajratib oladi.
 *
 * Backend odatda `{"detail": "..."}` qaytaradi, lekin Pydantic
 * validatsiyasi massiv beradi. Ikkalasini ham odam o'qiy oladigan
 * bitta satrga aylantiramiz — chaqiruvchi joyda har safar shu
 * tekshiruvni takrorlamaslik uchun.
 */
export function errorMessage(error, fallback = 'Xatolik yuz berdi') {
  const detail = error?.response?.data?.detail;

  if (typeof detail === 'string') return detail;

  if (Array.isArray(detail)) {
    return detail
      .map((item) => item.msg?.replace(/^Value error,\s*/, '') || String(item))
      .join('; ');
  }

  if (error?.code === 'ECONNABORTED') {
    return 'Server javob bermadi. Internetni tekshiring.';
  }
  if (!error?.response) {
    return 'Serverga ulanib bo\'lmadi. Internetni tekshiring.';
  }

  return error?.message || fallback;
}

export default api;
