/**
 * Kassa savati.
 *
 * Savat brauzerda saqlanadi (`localStorage`): sahifa tasodifan
 * yangilansa yoki brauzer yopilib qolsa, yig'ilgan savat yo'qolmasligi
 * kerak — kassada bu bir necha daqiqalik ishni yo'qotish demak.
 * Uzoqroq saqlash uchun «Chetga qo'yish» bor, u serverga yozadi.
 *
 * Summalar bu yerda faqat KO'RSATISH uchun hisoblanadi. Yakuniy hisob
 * har doim serverda: brauzerdagi hisobga ishonish narxni o'zgartirib
 * yuborish uchun ochiq eshik bo'lardi.
 */
import { create } from 'zustand';

const CART_KEY = 'ombor_cart';

function readCart() {
  try {
    const raw = localStorage.getItem(CART_KEY);
    const parsed = raw ? JSON.parse(raw) : null;
    return parsed && Array.isArray(parsed.items) ? parsed : { items: [], customerId: null };
  } catch {
    return { items: [], customerId: null };
  }
}

function persist(state) {
  try {
    localStorage.setItem(
      CART_KEY,
      JSON.stringify({ items: state.items, customerId: state.customerId }),
    );
  } catch {
    /* privat rejim yoki joy tugagan — savat baribir xotirada ishlaydi */
  }
}

/**
 * Bir martalik tranzaksiya identifikatori.
 *
 * Savat yig'ila boshlaganda bir marta yaratiladi va chek yopilguncha
 * o'zgarmaydi. Tarmoq uzilib, so'rov qayta yuborilsa, server shu
 * identifikator bo'yicha ikkinchi chek yaratmaydi.
 */
function newTxId() {
  return `tx-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

const initial = readCart();

const useCartStore = create((set, get) => ({
  items: initial.items,
  customerId: initial.customerId,
  discount: 0,
  discountPercent: 0,
  txId: newTxId(),

  /**
   * Tovar qo'shadi. Savatda allaqachon bo'lsa — miqdorini oshiradi.
   *
   * Aynan shu xatti-harakat kutiladi: kassir bir xil tovarni ikki marta
   * skanerlasa, ikkita alohida satr emas, "2 dona" chiqishi kerak.
   */
  add(product, qty = 1) {
    set((state) => {
      const index = state.items.findIndex((i) => i.product_id === product.id);
      let items;

      if (index >= 0) {
        items = state.items.map((item, i) =>
          i === index ? { ...item, qty: Number(item.qty) + Number(qty) } : item,
        );
      } else {
        items = [
          ...state.items,
          {
            product_id: product.id,
            name: product.name,
            barcode: product.barcode,
            unit: product.unit,
            allow_fractional: product.allow_fractional,
            stock: Number(product.stock),
            price: Number(product.sale_price),
            catalog_price: Number(product.sale_price),
            qty: Number(qty),
            discount: 0,
          },
        ];
      }

      const next = { ...state, items };
      persist(next);
      return { items };
    });
  },

  setQty(productId, qty) {
    set((state) => {
      const items =
        Number(qty) <= 0
          ? state.items.filter((i) => i.product_id !== productId)
          : state.items.map((i) =>
              i.product_id === productId ? { ...i, qty: Number(qty) } : i,
            );
      persist({ ...state, items });
      return { items };
    });
  },

  setPrice(productId, price) {
    set((state) => {
      const items = state.items.map((i) =>
        i.product_id === productId ? { ...i, price: Number(price) } : i,
      );
      persist({ ...state, items });
      return { items };
    });
  },

  setLineDiscount(productId, discount) {
    set((state) => {
      const items = state.items.map((i) =>
        i.product_id === productId ? { ...i, discount: Number(discount) || 0 } : i,
      );
      persist({ ...state, items });
      return { items };
    });
  },

  remove(productId) {
    set((state) => {
      const items = state.items.filter((i) => i.product_id !== productId);
      persist({ ...state, items });
      return { items };
    });
  },

  setCustomer(customerId) {
    set((state) => {
      persist({ ...state, customerId });
      return { customerId };
    });
  },

  setDiscount(value, isPercent = false) {
    set(isPercent
      ? { discountPercent: Number(value) || 0, discount: 0 }
      : { discount: Number(value) || 0, discountPercent: 0 });
  },

  /** Savatni to'liq tozalaydi va YANGI tranzaksiya identifikatorini beradi. */
  clear() {
    const empty = { items: [], customerId: null };
    persist(empty);
    set({ ...empty, discount: 0, discountPercent: 0, txId: newTxId() });
  },

  /** Chetga qo'yilgan savatni qaytarish. */
  load(items, customerId = null) {
    const next = { items, customerId };
    persist(next);
    set({ ...next, discount: 0, discountPercent: 0, txId: newTxId() });
  },

  /** Ko'rsatish uchun summalar. Yakuniy hisob — serverda. */
  totals() {
    const { items, discount, discountPercent } = get();

    const subtotal = items.reduce((sum, i) => sum + i.price * i.qty, 0);
    const lineDiscounts = items.reduce((sum, i) => sum + (i.discount || 0), 0);
    const afterLines = subtotal - lineDiscounts;

    const cartDiscount = discountPercent > 0
      ? (afterLines * discountPercent) / 100
      : discount;

    return {
      subtotal,
      discountTotal: lineDiscounts + cartDiscount,
      total: Math.max(0, afterLines - cartDiscount),
      count: items.length,
      qty: items.reduce((sum, i) => sum + i.qty, 0),
    };
  },

  /** Qoldiqdan oshib ketgan satrlar — kassada sariq ogohlantirish. */
  shortages() {
    return get().items.filter((i) => i.qty > i.stock);
  },
}));

export default useCartStore;
