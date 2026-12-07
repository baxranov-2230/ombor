/**
 * API chaqiruvlari — bitta joyda.
 *
 * Har bir modul uchun alohida fayl o'rniga bitta fayl: chaqiruvlar
 * qisqa (bir qatorli), va ularni bir joyda ko'rish qaysi endpoint
 * mavjudligini eslab qolishdan ko'ra oson.
 */
import api from './client';

const unwrap = (promise) => promise.then((r) => r.data);

// --- Kirish ---
export const authApi = {
  login: (data) => unwrap(api.post('/auth/login', data)),
  loginKey: (data) => unwrap(api.post('/auth/login-key', data)),
  register: (data) => unwrap(api.post('/auth/register', data)),
  verifyEmail: (data) => unwrap(api.post('/auth/verify-email', data)),
  resendCode: (data) => unwrap(api.post('/auth/resend-code', data)),
  me: () => unwrap(api.get('/auth/me')),
  logout: () => unwrap(api.post('/auth/logout')),
  requestReset: (data) => unwrap(api.post('/auth/password-reset', data)),
  verifyReset: (data) => unwrap(api.post('/auth/password-reset/verify', data)),
  confirmReset: (data) => unwrap(api.post('/auth/password-reset/confirm', data)),
  changePassword: (data) => unwrap(api.post('/auth/change-password', data)),
};

// --- Katalog ---
export const productApi = {
  list: (params) => unwrap(api.get('/products', { params })),
  posCatalog: () => unwrap(api.get('/products/pos')),
  get: (id) => unwrap(api.get(`/products/${id}`)),
  byBarcode: (code) => unwrap(api.get(`/products/barcode/${encodeURIComponent(code)}`)),
  // Ovozli qidiruv: { transcripts: [...] } → { match, quantity, items }
  smartSearch: (data) => unwrap(api.post('/products/smart-search', data)),
  // Ro'yxatni aytish: { transcripts: [...] } → { results: [{ status, quantity, items }] }
  voiceBatchSearch: (data) => unwrap(api.post('/products/voice-batch-search', data)),
  create: (data) => unwrap(api.post('/products', data)),
  update: (id, data) => unwrap(api.patch(`/products/${id}`, data)),
  toggleFavorite: (id) => unwrap(api.post(`/products/${id}/favorite`)),
  adjustStock: (id, data) => unwrap(api.post(`/products/${id}/stock`, data)),
  remove: (id) => unwrap(api.delete(`/products/${id}`)),
};

export const categoryApi = {
  list: (params) => unwrap(api.get('/categories', { params })),
  create: (data) => unwrap(api.post('/categories', data)),
  update: (id, data) => unwrap(api.patch(`/categories/${id}`, data)),
  remove: (id) => unwrap(api.delete(`/categories/${id}`)),
};

// --- Savdo ---
export const saleApi = {
  create: (data) => unwrap(api.post('/sales', data)),
  list: (params) => unwrap(api.get('/sales', { params })),
  get: (id) => unwrap(api.get(`/sales/${id}`)),
  cancel: (id, data) => unwrap(api.post(`/sales/${id}/cancel`, data)),
  heldList: () => unwrap(api.get('/sales/held/list')),
  hold: (data) => unwrap(api.post('/sales/held', data)),
  dropHeld: (id) => unwrap(api.delete(`/sales/held/${id}`)),
};

export const debtApi = {
  summary: (params) => unwrap(api.get('/debts/summary', { params })),
  sales: (params) => unwrap(api.get('/debts/sales', { params })),
  pay: (data) => unwrap(api.post('/debts/pay', data)),
  manual: (data) => unwrap(api.post('/debts/manual', data)),
  payments: (params) => unwrap(api.get('/debts/payments', { params })),
};

export const returnApi = {
  listSales: (params) => unwrap(api.get('/returns/sales', { params })),
  createSale: (data) => unwrap(api.post('/returns/sales', data)),
  findByReceipt: (no) => unwrap(api.get(`/returns/sales/by-receipt/${no}`)),
  cancelSale: (id, data) => unwrap(api.post(`/returns/sales/${id}/cancel`, data)),
  listSuppliers: (params) => unwrap(api.get('/returns/suppliers', { params })),
  createSupplier: (data) => unwrap(api.post('/returns/suppliers', data)),
  cancelSupplier: (id, data) => unwrap(api.post(`/returns/suppliers/${id}/cancel`, data)),
};

// --- Ombor ---
export const stockInApi = {
  list: (params) => unwrap(api.get('/stock-ins', { params })),
  get: (id) => unwrap(api.get(`/stock-ins/${id}`)),
  create: (data) => unwrap(api.post('/stock-ins', data)),
  cancel: (id, data) => unwrap(api.post(`/stock-ins/${id}/cancel`, data)),
};

export const stockApi = {
  writeOffs: (params) => unwrap(api.get('/stock/write-offs', { params })),
  createWriteOff: (data) => unwrap(api.post('/stock/write-offs', data)),
  cancelWriteOff: (id, data) => unwrap(api.post(`/stock/write-offs/${id}/cancel`, data)),
  audits: (params) => unwrap(api.get('/stock/audits', { params })),
  getAudit: (id) => unwrap(api.get(`/stock/audits/${id}`)),
  createAudit: (data) => unwrap(api.post('/stock/audits', data)),
  updateAudit: (id, data) => unwrap(api.patch(`/stock/audits/${id}`, data)),
  applyAudit: (id) => unwrap(api.post(`/stock/audits/${id}/apply`)),
  cancelAudit: (id, data) => unwrap(api.post(`/stock/audits/${id}/cancel`, data)),
};

export const labelApi = {
  issue: (productIds) =>
    unwrap(api.post('/labels/issue', null, { params: { product_ids: productIds } })),
  renderUrl: (code, symbology = 'ean13') =>
    `${import.meta.env.VITE_API_URL || '/rest/api/v1'}/labels/render/${encodeURIComponent(code)}?symbology=${symbology}`,
};

// --- Kontragentlar ---
export const customerApi = {
  list: (params) => unwrap(api.get('/customers', { params })),
  get: (id) => unwrap(api.get(`/customers/${id}`)),
  create: (data) => unwrap(api.post('/customers', data)),
  update: (id, data) => unwrap(api.patch(`/customers/${id}`, data)),
  remove: (id) => unwrap(api.delete(`/customers/${id}`)),
};

export const supplierApi = {
  list: (params) => unwrap(api.get('/suppliers', { params })),
  get: (id) => unwrap(api.get(`/suppliers/${id}`)),
  create: (data) => unwrap(api.post('/suppliers', data)),
  update: (id, data) => unwrap(api.patch(`/suppliers/${id}`, data)),
  remove: (id) => unwrap(api.delete(`/suppliers/${id}`)),
  payments: (id) => unwrap(api.get(`/suppliers/${id}/payments`)),
  pay: (data) => unwrap(api.post('/suppliers/payments', data)),
  cancelPayment: (id) => unwrap(api.post(`/suppliers/payments/${id}/cancel`)),
};

// --- Moliya va hisobot ---
export const expenseApi = {
  list: (params) => unwrap(api.get('/expenses', { params })),
  create: (data) => unwrap(api.post('/expenses', data)),
  update: (id, data) => unwrap(api.patch(`/expenses/${id}`, data)),
  remove: (id) => unwrap(api.delete(`/expenses/${id}`)),
  categories: () => unwrap(api.get('/expenses/categories/list')),
  createCategory: (data) => unwrap(api.post('/expenses/categories', data)),
};

export const statsApi = {
  get: (params) => unwrap(api.get('/stats', { params })),
  dashboard: () => unwrap(api.get('/stats/dashboard')),
};

// --- Onlayn do'kon ---
export const orderApi = {
  list: (params) => unwrap(api.get('/orders', { params })),
  get: (id) => unwrap(api.get(`/orders/${id}`)),
  setStatus: (id, data) => unwrap(api.patch(`/orders/${id}/status`, data)),
  banners: () => unwrap(api.get('/orders/banners/list')),
  createBanner: (data) => unwrap(api.post('/orders/banners', data)),
  updateBanner: (id, data) => unwrap(api.patch(`/orders/banners/${id}`, data)),
  removeBanner: (id) => unwrap(api.delete(`/orders/banners/${id}`)),
};

// --- Tizim ---
export const teamApi = {
  list: () => unwrap(api.get('/team')),
  permissions: () => unwrap(api.get('/team/permissions')),
  create: (data) => unwrap(api.post('/team', data)),
  update: (id, data) => unwrap(api.patch(`/team/${id}`, data)),
  newKey: (id) => unwrap(api.post(`/team/${id}/new-key`)),
  remove: (id) => unwrap(api.delete(`/team/${id}`)),
  devices: (id) => unwrap(api.get(`/team/${id}/devices`)),
  revokeDevice: (id) => unwrap(api.delete(`/team/devices/${id}`)),
  myDevices: () => unwrap(api.get('/team/me/devices')),
};

export const settingsApi = {
  getStore: () => unwrap(api.get('/settings/store')),
  updateStore: (data) => unwrap(api.patch('/settings/store', data)),
  updateShop: (data) => unwrap(api.patch('/settings/shop', data)),
  updateProfile: (data) => unwrap(api.patch('/settings/profile', data)),
  changeEmail: (data) => unwrap(api.post('/settings/profile/email', data)),
  notifications: (params) => unwrap(api.get('/settings/notifications', { params })),
  markRead: (params) => unwrap(api.post('/settings/notifications/read', null, { params })),
  upload: (file) => {
    const form = new FormData();
    form.append('file', file);
    // Content-Type ni ATAYLAB qo'ymaymiz: brauzer uni multipart
    // chegarasi (boundary) bilan birga o'zi qo'yishi kerak.
    return unwrap(
      api.post('/settings/upload', form, { headers: { 'Content-Type': undefined } }),
    );
  },
};

export const importApi = {
  templateUrl: () => `${import.meta.env.VITE_API_URL || '/rest/api/v1'}/import/products/template`,
  exportUrl: () => `${import.meta.env.VITE_API_URL || '/rest/api/v1'}/import/products/export`,
  upload: (file, params) => {
    const form = new FormData();
    form.append('file', file);
    return unwrap(
      api.post('/import/products', form, {
        params,
        headers: { 'Content-Type': undefined },
        // Excel import ming qatorli bo'lishi mumkin — standart
        // 30 soniya yetmasligi mumkin.
        timeout: 120000,
      }),
    );
  },
};

// --- Asosiy admin: quyi do'konlar ---
export const adminApi = {
  storeTypes: () => unwrap(api.get('/admin/store-types')),
  summary: () => unwrap(api.get('/admin/summary')),
  stores: () => unwrap(api.get('/admin/stores')),
  createStore: (data) => unwrap(api.post('/admin/stores', data)),
  updateStore: (id, data) => unwrap(api.patch(`/admin/stores/${id}`, data)),
  // O'chirish tasdig'i: do'kon nomi aynan yozilishi kerak.
  deleteStore: (id, confirm) =>
    unwrap(api.delete(`/admin/stores/${id}`, { params: { confirm } })),
  payments: (params) => unwrap(api.get('/admin/payments', { params })),
  addPayment: (storeId, data) => unwrap(api.post(`/admin/stores/${storeId}/payments`, data)),
  cancelPayment: (id) => unwrap(api.post(`/admin/payments/${id}/cancel`)),
};

export { default as api, errorMessage, tokenStore, deviceUid } from './client';
