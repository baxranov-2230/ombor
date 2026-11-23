import { useEffect, useMemo } from 'react';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';

import { setUnauthorizedHandler } from './api/client';
import router from './router';
import useAuthStore from './store/authStore';
import useUiStore from './store/uiStore';
import { buildTheme } from './theme';
import './i18n';

// So'rovlar keshi.
//
// `staleTime` — kassa bir necha ekran orasida tez-tez o'tadi, va har
// safar tovarlar ro'yxatini qayta so'rash keraksiz. Bir daqiqa — savdo
// tezligi uchun sezilmaydigan, lekin tarmoqni ancha yengillashtiradigan
// oraliq.
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      // Oynaga qaytganda avtomatik yangilamaymiz: kassir savat
      // to'ldirayotganda ro'yxat ostidan o'zgarib ketmasligi kerak.
      refetchOnWindowFocus: false,
      retry: (failureCount, error) => {
        // 4xx — mijoz xatosi, qayta urinish yordam bermaydi.
        const code = error?.response?.status;
        if (code >= 400 && code < 500) return false;
        return failureCount < 2;
      },
    },
  },
});

export default function App() {
  const theme = useUiStore((s) => s.theme);
  const bootstrap = useAuthStore((s) => s.bootstrap);
  const signOut = useAuthStore((s) => s.signOut);

  const muiTheme = useMemo(() => buildTheme(theme), [theme]);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  useEffect(() => {
    // Refresh ham ishlamay qolsa (seans butunlay tugadi) — holatni
    // tozalaymiz, router esa foydalanuvchini kirish ekraniga olib
    // chiqadi.
    setUnauthorizedHandler(() => {
      useAuthStore.setState({ user: null, store: null, loading: false });
    });
  }, [signOut]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  return (
    <ThemeProvider theme={muiTheme}>
      <CssBaseline />
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
        <ToastContainer
          position="bottom-right"
          autoClose={3500}
          theme={theme === 'light' ? 'light' : 'dark'}
          newestOnTop
          closeOnClick
          pauseOnFocusLoss={false}
        />
      </QueryClientProvider>
    </ThemeProvider>
  );
}
