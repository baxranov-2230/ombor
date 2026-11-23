/**
 * Kirish ekranlarining karkasi.
 *
 * Chapda — brend va imkoniyatlar (keng ekranda), o'ngda forma. Tor
 * ekranda faqat forma qoladi: telefonda reklama bloki foydalanuvchini
 * kirish maydonlaridan uzoqlashtiradi.
 */
import { Box, Typography, useMediaQuery, useTheme } from '@mui/material';
import {
  CloudDoneOutlined,
  InsightsOutlined,
  PointOfSaleOutlined,
  QrCodeScannerOutlined,
} from '@mui/icons-material';
import { Navigate, Outlet } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import LoadingScreen from '../components/common/LoadingScreen';
import useAuthStore from '../store/authStore';

const FEATURES = [
  { icon: <PointOfSaleOutlined />, uz: 'Tez kassa', ru: 'Быстрая касса' },
  { icon: <QrCodeScannerOutlined />, uz: 'Shtrix-kod skaneri', ru: 'Сканер штрихкодов' },
  { icon: <InsightsOutlined />, uz: 'Foyda va hisobotlar', ru: 'Прибыль и отчёты' },
  { icon: <CloudDoneOutlined />, uz: 'Har qanday qurilmadan', ru: 'С любого устройства' },
];

export default function AuthLayout() {
  const theme = useTheme();
  const { i18n } = useTranslation();
  const isWide = useMediaQuery(theme.breakpoints.up('md'));
  const c = theme.palette.custom;

  const user = useAuthStore((s) => s.user);
  const loading = useAuthStore((s) => s.loading);

  if (loading) return <LoadingScreen />;
  // Kirgan foydalanuvchi kirish ekranida turmasligi kerak.
  if (user) return <Navigate to="/" replace />;

  const lang = i18n.language === 'ru' ? 'ru' : 'uz';

  return (
    <Box
      sx={{
        minHeight: '100dvh',
        display: 'grid',
        gridTemplateColumns: { xs: '1fr', md: '1.05fr 1fr' },
        bgcolor: c.bg,
      }}
    >
      {isWide && (
        <Box
          sx={{
            position: 'relative',
            overflow: 'hidden',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            p: 7,
            // Ikki rangli yumshoq gradient: ekran "yassi qora"
            // bo'lib qolmasligi uchun, lekin formaga xalaqit
            // bermaydigan darajada past kontrastda.
            background: `radial-gradient(1100px 620px at 12% 18%, ${c.accent}1F, transparent 60%),
                         radial-gradient(900px 560px at 88% 82%, ${c.info}17, transparent 62%),
                         ${c.surface}`,
            borderRight: `1px solid ${c.border}`,
          }}
        >
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 5 }}>
            <Box
              sx={{
                width: 54,
                height: 54,
                borderRadius: '16px',
                display: 'grid',
                placeItems: 'center',
                background: `linear-gradient(135deg, ${c.accent}, ${c.info})`,
                color: '#03150E',
                fontWeight: 800,
                fontSize: 25,
              }}
            >
              O
            </Box>
            <Box>
              <Typography variant="h2" sx={{ lineHeight: 1.1 }}>Ombor POS</Typography>
              <Typography variant="body2" color="text.secondary">
                {lang === 'ru' ? 'касса и склад — в браузере' : "kassa va ombor — brauzerda"}
              </Typography>
            </Box>
          </Box>

          <Box sx={{ display: 'grid', gap: 2.25, maxWidth: 420 }}>
            {FEATURES.map((f) => (
              <Box key={f.uz} sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
                <Box
                  sx={{
                    width: 42,
                    height: 42,
                    borderRadius: '13px',
                    display: 'grid',
                    placeItems: 'center',
                    bgcolor: `${c.accent}17`,
                    color: c.accent,
                    border: `1px solid ${c.accent}30`,
                    flexShrink: 0,
                  }}
                >
                  {f.icon}
                </Box>
                <Typography sx={{ fontWeight: 500 }}>{f[lang]}</Typography>
              </Box>
            ))}
          </Box>
        </Box>
      )}

      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          p: { xs: 2.5, md: 5 },
        }}
      >
        <Box sx={{ width: '100%', maxWidth: 420 }}>
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}
