/**
 * Telefondagi pastki panel.
 *
 * Faqat TO'RTTA bo'lim: kassa, tovarlar, tarix va menyu. Ko'proq
 * bo'lim yorliqlarni o'qib bo'lmas darajada siqib qo'yadi — qolgan
 * hamma narsa yon menyuda.
 */
import { BottomNavigation, BottomNavigationAction, Paper, useTheme } from '@mui/material';
import {
  Inventory2Outlined,
  MenuRounded,
  PointOfSaleOutlined,
  PaymentsOutlined,
  ReceiptLongOutlined,
  StorefrontOutlined,
} from '@mui/icons-material';
import { useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import useAuthStore from '../../store/authStore';
import useUiStore from '../../store/uiStore';

export default function BottomNav() {
  const { t } = useTranslation();
  const theme = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const toggleNav = useUiStore((s) => s.toggleNav);
  const can = useAuthStore((s) => s.can);
  const c = theme.palette.custom;

  const isAdmin = useAuthStore((s) => Boolean(s.user?.is_superadmin));

  const items = (isAdmin
    ? [
        { to: '/stores', key: 'stores', icon: <StorefrontOutlined /> },
        { to: '/payments', key: 'payments', icon: <PaymentsOutlined /> },
      ]
    : [
        can('can_sell') && { to: '/', key: 'sale', icon: <PointOfSaleOutlined /> },
        { to: '/products', key: 'products', icon: <Inventory2Outlined /> },
        can('can_view_history') && { to: '/history', key: 'history', icon: <ReceiptLongOutlined /> },
      ]
  ).filter(Boolean);

  return (
    <Paper
      elevation={0}
      sx={{
        position: 'fixed',
        bottom: 0,
        left: 0,
        right: 0,
        zIndex: theme.zIndex.appBar,
        borderRadius: 0,
        borderTop: `1px solid ${c.border}`,
        bgcolor: `${c.surface}F2`,
        backdropFilter: 'blur(12px)',
        // iPhone'dagi pastki "uy" chizig'i tugmalarni yopib
        // qo'ymasligi uchun.
        pb: 'env(safe-area-inset-bottom)',
      }}
    >
      <BottomNavigation
        value={location.pathname}
        showLabels
        sx={{
          bgcolor: 'transparent',
          '& .Mui-selected': { color: `${c.accent} !important` },
          '& .MuiBottomNavigationAction-root': { color: c.textMuted, minWidth: 60 },
        }}
      >
        {items.map((item) => (
          <BottomNavigationAction
            key={item.to}
            value={item.to}
            label={t(`nav.${item.key}`)}
            icon={item.icon}
            onClick={() => navigate(item.to)}
          />
        ))}
        <BottomNavigationAction
          value="__menu"
          label="Menyu"
          icon={<MenuRounded />}
          onClick={toggleNav}
        />
      </BottomNavigation>
    </Paper>
  );
}
