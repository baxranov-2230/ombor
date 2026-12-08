/**
 * Marshrutlar.
 *
 * Kassa (`/`) va tovarlar dastlabki paketda keladi — ular smenaning
 * birinchi soniyalarida ochiladi. Qolgan ekranlar `lazy` bilan: hujjatlar,
 * statistika va sozlamalar haftada bir marta ochiladi, va ularni birinchi
 * yuklashga qo'shish kassaning ishga tushishini sekinlashtirardi.
 */
import { lazy, Suspense } from 'react';
import { createBrowserRouter, Navigate, Outlet } from 'react-router-dom';

import AppLayout from '../layouts/AppLayout';
import AuthLayout from '../layouts/AuthLayout';
import LoadingScreen from '../components/common/LoadingScreen';
import RequirePermission from '../components/common/RequirePermission';
import TabbedPage from '../components/common/TabbedPage';
import LoginPage from '../pages/LoginPage';
import SalePage from '../pages/SalePage';
import ProductsPage from '../pages/ProductsPage';

const DashboardPage = lazy(() => import('../pages/DashboardPage'));
const CategoriesPage = lazy(() => import('../pages/CategoriesPage'));
const StatsPage = lazy(() => import('../pages/StatsPage'));
const HistoryPage = lazy(() => import('../pages/HistoryPage'));
const DebtsPage = lazy(() => import('../pages/DebtsPage'));
const ReturnsPage = lazy(() => import('../pages/ReturnsPage'));
const StockInPage = lazy(() => import('../pages/StockInPage'));
const WriteOffPage = lazy(() => import('../pages/WriteOffPage'));
const AuditPage = lazy(() => import('../pages/AuditPage'));
const CustomersPage = lazy(() => import('../pages/CustomersPage'));
const SuppliersPage = lazy(() => import('../pages/SuppliersPage'));
const ExpensesPage = lazy(() => import('../pages/ExpensesPage'));
const OrdersPage = lazy(() => import('../pages/OrdersPage'));
const TeamPage = lazy(() => import('../pages/TeamPage'));
const SettingsPage = lazy(() => import('../pages/SettingsPage'));
const LabelsPage = lazy(() => import('../pages/LabelsPage'));
const ImportPage = lazy(() => import('../pages/ImportPage'));
const StoresPage = lazy(() => import('../pages/StoresPage'));
const PaymentsPage = lazy(() => import('../pages/PaymentsPage'));
const NotFoundPage = lazy(() => import('../pages/NotFoundPage'));

/** Lazy sahifalarni yuklash indikatori bilan o'raydi. */
function Lazy() {
  return (
    <Suspense fallback={<LoadingScreen />}>
      <Outlet />
    </Suspense>
  );
}

/**
 * Marshrut + unga kerakli ruxsat.
 *
 * Ruxsat interfeys darajasida ham tekshiriladi (menyuda ko'rinmasin),
 * ham marshrut darajasida (to'g'ridan-to'g'ri havola bilan kirib
 * bo'lmasin). Haqiqiy himoya baribir serverda — bu esa foydalanuvchiga
 * "ruxsat yo'q" degan tushunarli ekran ko'rsatish uchun.
 */
const guarded = (element, ...permissions) => (
  <RequirePermission permissions={permissions}>{element}</RequirePermission>
);

// --- Yorliqli sahifalar ----------------------------------------------------
// Bir-biriga bog'liq bo'limlar bitta menyu bandiga jamlangan: menyu
// 19 banddan 13 taga qisqardi. Har bir yorliqning ruxsati alohida
// tekshiriladi; sahifaning o'ziga esa yorliqlardan BIRORTASIGA ruxsat
// bo'lsa kirish mumkin.

const DASHBOARD_TABS = [
  { key: 'today', labelKey: 'nav.today', element: <DashboardPage />, perm: null },
  { key: 'stats', labelKey: 'nav.stats', element: <StatsPage />, perm: ['can_view_statistics'] },
];

const PRODUCTS_TABS = [
  { key: 'list', labelKey: 'nav.products', element: <ProductsPage />, perm: null },
  { key: 'categories', labelKey: 'nav.categories', element: <CategoriesPage />, perm: ['can_manage_categories'] },
  { key: 'labels', labelKey: 'nav.labels', element: <LabelsPage />, perm: ['can_manage_products'] },
  { key: 'import', labelKey: 'nav.import', element: <ImportPage />, perm: ['can_add_product', 'can_manage_products'] },
];

const HISTORY_TABS = [
  { key: 'sales', labelKey: 'nav.receipts', element: <HistoryPage />, perm: ['can_view_history'] },
  { key: 'returns', labelKey: 'nav.returns', element: <ReturnsPage />, perm: ['can_manage_returns'] },
];
const HISTORY_PERMS = ['can_view_history', 'can_manage_returns'];

const CUSTOMERS_TABS = [
  { key: 'list', labelKey: 'nav.customers', element: <CustomersPage />, perm: ['can_manage_customers', 'can_sell_debt'] },
  { key: 'debts', labelKey: 'nav.debtors', element: <DebtsPage />, perm: ['can_sell_debt', 'can_view_history'] },
];
const CUSTOMERS_PERMS = ['can_manage_customers', 'can_sell_debt', 'can_view_history'];

/** Eski manzil — yangi joyga. Saqlab qo'yilgan havolalar buzilmasin. */
const moved = (to) => <Navigate to={to} replace />;

const router = createBrowserRouter([
  {
    path: '/login',
    element: <AuthLayout />,
    children: [{ index: true, element: <LoginPage /> }],
  },
  {
    path: '/',
    element: <AppLayout />,
    children: [
      // Kassa — standart ekran. Sotuvchi tizimga kirgach aynan shu
      // yerga tushishi kerak, bosh sahifaga emas.
      { index: true, element: guarded(<SalePage />, 'can_sell') },
      { path: 'products', element: <TabbedPage tabs={PRODUCTS_TABS} /> },
      {
        element: <Lazy />,
        children: [
          { path: 'dashboard', element: <TabbedPage tabs={DASHBOARD_TABS} /> },
          { path: 'history', element: guarded(<TabbedPage tabs={HISTORY_TABS} />, ...HISTORY_PERMS) },
          { path: 'customers', element: guarded(<TabbedPage tabs={CUSTOMERS_TABS} />, ...CUSTOMERS_PERMS) },
          { path: 'stock-in', element: guarded(<StockInPage />, 'can_stock_in') },
          { path: 'write-offs', element: guarded(<WriteOffPage />, 'can_stock_in') },
          { path: 'audits', element: guarded(<AuditPage />, 'can_inventory') },
          { path: 'suppliers', element: guarded(<SuppliersPage />, 'can_stock_in') },
          { path: 'expenses', element: guarded(<ExpensesPage />, 'can_manage_expenses') },
          { path: 'orders', element: guarded(<OrdersPage />, 'can_online_shop') },
          { path: 'team', element: guarded(<TeamPage />, 'can_manage_users') },
          { path: 'settings', element: <SettingsPage /> },
          // Faqat asosiy admin: do'konlar va to'lovlar.
          {
            path: 'stores',
            element: <RequirePermission superadmin><StoresPage /></RequirePermission>,
          },
          {
            path: 'payments',
            element: <RequirePermission superadmin><PaymentsPage /></RequirePermission>,
          },
          { path: '404', element: <NotFoundPage /> },

          // Birlashtirilgan bo'limlarning eski manzillari.
          { path: 'stats', element: moved('/dashboard?tab=stats') },
          { path: 'returns', element: moved('/history?tab=returns') },
          { path: 'debts', element: moved('/customers?tab=debts') },
          { path: 'categories', element: moved('/products?tab=categories') },
          { path: 'labels', element: moved('/products?tab=labels') },
          { path: 'import', element: moved('/products?tab=import') },
        ],
      },
      { path: '*', element: <Navigate to="/404" replace /> },
    ],
  },
]);

export default router;
