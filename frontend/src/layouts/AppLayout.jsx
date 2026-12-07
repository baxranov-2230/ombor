/**
 * Asosiy karkas: yon menyu + tepa panel + mazmun.
 *
 * Keng ekranda yon menyu doim ochiq (kassa kompyuterda ishlaydi va
 * bo'limlar orasida tez o'tish kerak). Tor ekranda u ustidan chiqadigan
 * panelga aylanadi, pastda esa eng kerakli to'rtta bo'lim uchun panel
 * turadi — telefonda menyuni ochish uchun ikki marta bosish ortiqcha.
 */
import { useEffect } from 'react';
import { Box, Toolbar, useMediaQuery, useTheme } from '@mui/material';
import { Navigate, Outlet, useLocation } from 'react-router-dom';

import BottomNav from '../components/common/BottomNav';
import LoadingScreen from '../components/common/LoadingScreen';
import SideNav, { SIDENAV_WIDTH } from '../components/common/SideNav';
import TopBar from '../components/common/TopBar';
import useAuthStore from '../store/authStore';
import useUiStore from '../store/uiStore';

// Asosiy admin ochishi mumkin bo'lgan bo'limlar. Qolgani (kassa,
// tovarlar, hisobotlar) — do'kon egasi va xodimlar uchun.
export const ADMIN_PATHS = ['/stores', '/payments', '/settings', '/404'];

export default function AppLayout() {
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'));
  const location = useLocation();

  const user = useAuthStore((s) => s.user);
  const loading = useAuthStore((s) => s.loading);
  const closeNav = useUiStore((s) => s.closeNav);

  // Sahifa almashganda mobil menyu yopilsin — aks holda u tanlangan
  // bo'limning ustida qolib ketadi.
  useEffect(() => {
    closeNav();
  }, [location.pathname, closeNav]);

  if (loading) return <LoadingScreen />;

  if (user?.is_superadmin && !ADMIN_PATHS.some((p) => location.pathname.startsWith(p))) {
    return <Navigate to="/stores" replace />;
  }

  if (!user) {
    // Qayerga kirmoqchi bo'lganini eslab qolamiz: kirgandan keyin
    // foydalanuvchi o'sha sahifaga qaytadi, bosh sahifaga emas.
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return (
    <Box sx={{ display: 'flex', minHeight: '100dvh', bgcolor: 'background.default' }}>
      <SideNav />

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          minWidth: 0, // grid ichidagi bola kengaymasligi uchun
          display: 'flex',
          flexDirection: 'column',
          width: { md: `calc(100% - ${SIDENAV_WIDTH}px)` },
        }}
      >
        <TopBar />
        {/* Tepa panel `fixed` — mazmun uning ostiga tushmasligi uchun. */}
        <Toolbar sx={{ minHeight: { xs: 60, md: 64 } }} />

        <Box
          sx={{
            flexGrow: 1,
            p: { xs: 1.5, md: 2.5 },
            // Telefonda pastdagi panel mazmunni yopib qo'ymasligi kerak.
            pb: { xs: 10, md: 2.5 },
            minWidth: 0,
          }}
        >
          <Outlet />
        </Box>
      </Box>

      {isMobile && <BottomNav />}
    </Box>
  );
}
