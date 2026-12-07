import { Box, Button, Typography, useTheme } from '@mui/material';
import { LockOutlined } from '@mui/icons-material';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import useAuthStore from '../../store/authStore';

/**
 * Ruxsati bo'lmagan sahifani to'sadi.
 *
 * Bo'sh ekran yoki 404 emas, TUSHUNARLI xabar: foydalanuvchi havolani
 * hamkasbidan olgan bo'lishi mumkin, va "nima uchun ochilmadi" degan
 * savolga javob bo'lishi kerak.
 *
 * Bu interfeys darajasidagi to'siq. Haqiqiy himoya serverda — bu yerdagi
 * tekshiruvni chetlab o'tgan so'rov ham 403 oladi.
 */
export default function RequirePermission({ permissions = [], superadmin = false, children }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const navigate = useNavigate();
  const canAny = useAuthStore((s) => s.canAny);
  const isSuperadmin = useAuthStore((s) => Boolean(s.user?.is_superadmin));
  const c = theme.palette.custom;

  // `superadmin` — asosiy admin sahifasi: oddiy ega ham kira olmaydi.
  const allowed = superadmin
    ? isSuperadmin
    : permissions.length === 0 || canAny(...permissions);
  if (allowed) return children;

  return (
    <Box
      sx={{
        minHeight: '55vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 2,
        textAlign: 'center',
        px: 3,
      }}
    >
      <Box
        sx={{
          width: 64,
          height: 64,
          borderRadius: '18px',
          display: 'grid',
          placeItems: 'center',
          bgcolor: `${c.warn}1A`,
          color: c.warn,
        }}
      >
        <LockOutlined sx={{ fontSize: 30 }} />
      </Box>
      <Typography variant="h3">{t('common.noPermission')}</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 380 }}>
        Kerak bo'lsa do'kon egasidan ruxsat so'rang.
      </Typography>
      <Button variant="outlined" onClick={() => navigate('/')}>
        {t('common.goHome')}
      </Button>
    </Box>
  );
}
