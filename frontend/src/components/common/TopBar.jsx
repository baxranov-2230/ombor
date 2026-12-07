/**
 * Tepa panel: menyu tugmasi, do'kon nomi, soat, tarmoq holati, profil.
 *
 * Soat ataylab turadi: kassa ekrani ko'pincha kompyuterning yagona
 * ochiq oynasi bo'ladi, va kassir vaqtni shu yerdan qaraydi.
 */
import { useEffect, useState } from 'react';
import {
  AppBar,
  Avatar,
  Badge,
  Box,
  Chip,
  Divider,
  IconButton,
  ListItemIcon,
  Menu,
  MenuItem,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import {
  DarkModeOutlined,
  LightModeOutlined,
  LogoutOutlined,
  MenuRounded,
  NightsStayOutlined,
  NotificationsNoneRounded,
  PersonOutlineRounded,
  RefreshRounded,
  TranslateRounded,
} from '@mui/icons-material';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useQuery } from '@tanstack/react-query';

import { settingsApi } from '../../api';
import { initials } from '../../utils/format';
import useAuthStore from '../../store/authStore';
import useUiStore from '../../store/uiStore';

const THEME_ICONS = {
  dark: <DarkModeOutlined fontSize="small" />,
  light: <LightModeOutlined fontSize="small" />,
  midnight: <NightsStayOutlined fontSize="small" />,
};

/** Soat — daqiqada bir marta yangilanadi. */
function Clock() {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    // Sekundma-sekund yangilash keraksiz qayta chizish; daqiqa yetarli.
    const timer = setInterval(() => setNow(new Date()), 30_000);
    return () => clearInterval(timer);
  }, []);

  const pad = (n) => String(n).padStart(2, '0');

  return (
    <Box sx={{ textAlign: 'right', lineHeight: 1.1, mr: 0.5 }}>
      <Typography sx={{ fontWeight: 700, fontSize: '0.95rem' }} className="num">
        {pad(now.getHours())}:{pad(now.getMinutes())}
      </Typography>
      <Typography variant="caption" sx={{ fontSize: '0.68rem' }}>
        {pad(now.getDate())}.{pad(now.getMonth() + 1)}.{now.getFullYear()}
      </Typography>
    </Box>
  );
}

/** Tarmoq holati — offline bo'lganda kassir buni darhol bilishi kerak. */
function NetworkBadge() {
  const [online, setOnline] = useState(navigator.onLine);
  const theme = useTheme();
  const c = theme.palette.custom;

  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener('online', up);
    window.addEventListener('offline', down);
    return () => {
      window.removeEventListener('online', up);
      window.removeEventListener('offline', down);
    };
  }, []);

  // Hammasi joyida bo'lsa hech narsa ko'rsatmaymiz: "onlayn" yozuvi
  // 99% vaqt turadi va shu sababli e'tibordan chiqadi. Uzilish esa
  // aynan shuning uchun ko'zga tashlanadi.
  if (online) return null;

  return (
    <Chip
      size="small"
      label="Oflayn"
      sx={{ bgcolor: `${c.danger}22`, color: c.danger, border: `1px solid ${c.danger}55`, fontWeight: 600 }}
    />
  );
}

export default function TopBar() {
  const { t } = useTranslation();
  const theme = useTheme();
  const navigate = useNavigate();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'));
  const c = theme.palette.custom;

  const user = useAuthStore((s) => s.user);
  const store = useAuthStore((s) => s.store);
  const signOut = useAuthStore((s) => s.signOut);
  const toggleNav = useUiStore((s) => s.toggleNav);
  const themeName = useUiStore((s) => s.theme);
  const setTheme = useUiStore((s) => s.setTheme);
  const lang = useUiStore((s) => s.lang);
  const setLang = useUiStore((s) => s.setLang);

  const [anchor, setAnchor] = useState(null);

  const { data: notifications } = useQuery({
    queryKey: ['notifications', 'unread'],
    queryFn: () => settingsApi.notifications({ only_unread: true, size: 1 }),
    // Adminda do'kon bildirishnomalari yo'q.
    enabled: !user?.is_superadmin,
    // Yangi buyurtma va tugagan tovar haqidagi xabar kechikmasligi
    // kerak, lekin har soniya so'rash ham ortiqcha.
    refetchInterval: 60_000,
  });

  const unread = notifications?.total || 0;

  const nextTheme = () => {
    const order = ['dark', 'light', 'midnight'];
    setTheme(order[(order.indexOf(themeName) + 1) % order.length]);
  };

  const handleSignOut = async () => {
    setAnchor(null);
    await signOut();
    navigate('/login', { replace: true });
  };

  return (
    <AppBar
      position="fixed"
      elevation={0}
      sx={{
        width: { md: 'calc(100% - 252px)' },
        ml: { md: '252px' },
        bgcolor: `${c.surface}E6`,
        // Panel ostidagi mazmun sezilib tursin — bu qatlamlarni
        // ajratadi va interfeysni "yassi" bo'lishdan saqlaydi.
        backdropFilter: 'blur(12px)',
        borderBottom: `1px solid ${c.border}`,
        color: c.text,
      }}
    >
      <Toolbar sx={{ minHeight: { xs: 60, md: 64 }, gap: 1 }}>
        {isMobile && (
          <IconButton edge="start" onClick={toggleNav} sx={{ color: c.text }}>
            <MenuRounded />
          </IconButton>
        )}

        <Box sx={{ minWidth: 0, flexGrow: 1 }}>
          <Typography sx={{ fontWeight: 700, fontSize: '1rem' }} noWrap>
            {user?.is_superadmin ? t('stores.panelTitle') : store?.name}
          </Typography>
          {!isMobile && (
            <Typography variant="caption" noWrap sx={{ display: 'block' }}>
              {user?.full_name}
            </Typography>
          )}
        </Box>

        <NetworkBadge />
        {!isMobile && <Clock />}

        <Tooltip title={t(`settings.theme${themeName[0].toUpperCase()}${themeName.slice(1)}`)}>
          <IconButton onClick={nextTheme} sx={{ color: c.textMuted }}>
            {THEME_ICONS[themeName]}
          </IconButton>
        </Tooltip>

        <Tooltip title={t('settings.language')}>
          <IconButton onClick={() => setLang(lang === 'uz' ? 'ru' : 'uz')} sx={{ color: c.textMuted }}>
            <TranslateRounded fontSize="small" />
          </IconButton>
        </Tooltip>

        {!user?.is_superadmin && (
          <IconButton sx={{ color: c.textMuted }} onClick={() => navigate('/dashboard')}>
            <Badge badgeContent={unread} color="error" max={99}>
              <NotificationsNoneRounded fontSize="small" />
            </Badge>
          </IconButton>
        )}

        <Tooltip title="Yangilash">
          <IconButton onClick={() => window.location.reload()} sx={{ color: c.textMuted }}>
            <RefreshRounded fontSize="small" />
          </IconButton>
        </Tooltip>

        <IconButton onClick={(e) => setAnchor(e.currentTarget)} sx={{ p: 0.5 }}>
          <Avatar
            sx={{
              width: 34,
              height: 34,
              fontSize: '0.82rem',
              fontWeight: 700,
              bgcolor: `${c.accent}22`,
              color: c.accent,
              border: `1px solid ${c.accent}55`,
            }}
          >
            {initials(user?.full_name)}
          </Avatar>
        </IconButton>

        <Menu
          anchorEl={anchor}
          open={Boolean(anchor)}
          onClose={() => setAnchor(null)}
          PaperProps={{ sx: { minWidth: 220, bgcolor: c.surfaceAlt, border: `1px solid ${c.border}` } }}
        >
          <Box sx={{ px: 2, py: 1.25 }}>
            <Typography sx={{ fontWeight: 600 }} noWrap>{user?.full_name}</Typography>
            <Typography variant="caption" noWrap sx={{ display: 'block' }}>
              {user?.email || user?.role_title || t('team.worker')}
            </Typography>
          </Box>
          <Divider sx={{ borderColor: c.border }} />
          <MenuItem onClick={() => { setAnchor(null); navigate('/settings'); }}>
            <ListItemIcon><PersonOutlineRounded fontSize="small" /></ListItemIcon>
            {t('settings.profile')}
          </MenuItem>
          <MenuItem onClick={handleSignOut} sx={{ color: c.danger }}>
            <ListItemIcon><LogoutOutlined fontSize="small" sx={{ color: c.danger }} /></ListItemIcon>
            {t('auth.logout')}
          </MenuItem>
        </Menu>
      </Toolbar>
    </AppBar>
  );
}
