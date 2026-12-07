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
      { path: 'products', element: <ProductsPage /> },
      {
        element: <Lazy />,
        children: [
          { path: 'dashboard', element: <DashboardPage /> },
          { path: 'categories', element: guarded(<CategoriesPage />, 'can_manage_categories') },
          { path: 'stats', element: guarded(<StatsPage />, 'can_view_statistics') },
          { path: 'history', element: guarded(<HistoryPage />, 'can_view_history') },
          { path: 'debts', element: guarded(<DebtsPage />, 'can_sell_debt', 'can_view_history') },
          { path: 'returns', element: guarded(<ReturnsPage />, 'can_manage_returns') },
          { path: 'stock-in', element: guarded(<StockInPage />, 'can_stock_in') },
          { path: 'write-offs', element: guarded(<WriteOffPage />, 'can_stock_in') },
          { path: 'audits', element: guarded(<AuditPage />, 'can_inventory') },
          { path: 'customers', element: guarded(<CustomersPage />, 'can_manage_customers', 'can_sell_debt') },
          { path: 'suppliers', element: guarded(<SuppliersPage />, 'can_stock_in') },
          { path: 'expenses', element: guarded(<ExpensesPage />, 'can_manage_expenses') },
          { path: 'orders', element: guarded(<OrdersPage />, 'can_online_shop') },
          { path: 'labels', element: guarded(<LabelsPage />, 'can_manage_products') },
          { path: 'import', element: guarded(<ImportPage />, 'can_add_product', 'can_manage_products') },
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
        ],
      },
      { path: '*', element: <Navigate to="/404" replace /> },
    ],
  },
]);

export default router;
