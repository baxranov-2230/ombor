/**
 * Yon menyu.
 *
 * Bo'limlar guruhlangan: Savdo → Ombor → Moliya → Tizim. Bu tartib
 * ish kunining oqimiga mos — kassir kun bo'yi birinchi guruhda ishlaydi,
 * omborchi ikkinchisida, ega esa oxirgi ikkitasida.
 *
 * Ruxsati yo'q bo'lim KO'RSATILMAYDI (o'chirilgan holda emas): kassirga
 * hech qachon ocholmaydigan oltita kulrang qator ko'rsatish faqat
 * ekranni to'ldiradi.
 */
import {
  Box,
  Chip,
  Divider,
  Drawer,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import {
  FactCheckOutlined,
  Inventory2Outlined,
  LocalShippingOutlined,
  MoneyOffOutlined,
  PeopleAltOutlined,
  PointOfSaleOutlined,
  ReceiptLongOutlined,
  SettingsOutlined,
  ShoppingBagOutlined,
  SpaceDashboardOutlined,
  VpnKeyOutlined,
  WarehouseOutlined,
  DeleteSweepOutlined,
  StorefrontOutlined,
  PaymentsOutlined,
} from '@mui/icons-material';
import { NavLink, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import useAuthStore from '../../store/authStore';
import useUiStore from '../../store/uiStore';

export const SIDENAV_WIDTH = 252;

// Menyu tuzilishi. `perm` — bo'limni ko'rsatish uchun kerakli ruxsat
// (bittasi yetarli). `null` — hammaga ko'rinadi.
//
// Bog'liq bo'limlar bitta bandga jamlangan, ular sahifa ichida yorliq
// bo'lib ochiladi (qarang: router/index.jsx):
//   Bosh sahifa  — bugungi holat + Statistika
//   Savdo tarixi — cheklar + Qaytarishlar
//   Tovarlar     — ro'yxat + Kategoriyalar + Yorliqlar + Excel import
//   Mijozlar     — ro'yxat + Qarzdorlar
// Shuning uchun bu bandlarning ruxsati — yorliqlar ruxsatlarining
// birlashmasi: birorta yorliqqa ruxsat bo'lsa, band ko'rinadi.
const DASHBOARD_ITEM = { to: '/dashboard', key: 'dashboard', icon: <SpaceDashboardOutlined />, perm: null };

const GROUPS = [
  {
    titleKey: 'nav.groupSale',
    items: [
      { to: '/', key: 'sale', icon: <PointOfSaleOutlined />, perm: ['can_sell'], exact: true },
      { to: '/history', key: 'history', icon: <ReceiptLongOutlined />, perm: ['can_view_history', 'can_manage_returns'] },
      { to: '/orders', key: 'orders', icon: <ShoppingBagOutlined />, perm: ['can_online_shop'] },
    ],
  },
  {
    titleKey: 'nav.groupStock',
    items: [
      { to: '/products', key: 'products', icon: <Inventory2Outlined />, perm: null },
      { to: '/stock-in', key: 'stockin', icon: <WarehouseOutlined />, perm: ['can_stock_in'] },
      // Yetkazib beruvchilar kirim bilan birga ishlatiladi (ruxsati ham
      // bir xil), shuning uchun Moliyadan shu yerga ko'chirildi.
      { to: '/suppliers', key: 'suppliers', icon: <LocalShippingOutlined />, perm: ['can_stock_in'] },
      { to: '/write-offs', key: 'writeoff', icon: <DeleteSweepOutlined />, perm: ['can_stock_in'] },
      { to: '/audits', key: 'audit', icon: <FactCheckOutlined />, perm: ['can_inventory'] },
    ],
  },
  {
    titleKey: 'nav.groupMoney',
    items: [
      {
        to: '/customers',
        key: 'customers',
        icon: <PeopleAltOutlined />,
        perm: ['can_manage_customers', 'can_sell_debt', 'can_view_history'],
      },
      { to: '/expenses', key: 'expenses', icon: <MoneyOffOutlined />, perm: ['can_manage_expenses'] },
    ],
  },
  {
    titleKey: 'nav.groupSystem',
    items: [
      { to: '/team', key: 'team', icon: <VpnKeyOutlined />, perm: ['can_manage_users'] },
      { to: '/settings', key: 'settings', icon: <SettingsOutlined />, perm: null },
    ],
  },
];

/**
 * Do'kon foydalanuvchisi menyusi.
 *
 * Ega uchun Bosh sahifa eng tepada, guruhsiz turadi — u kunni shu
 * yerdan boshlaydi. Kassir esa kunni kassada boshlaydi, shuning uchun
 * unda Bosh sahifa Savdo guruhida, Kassadan keyin turadi.
 */
function storeGroups(isOwner) {
  if (isOwner) return [{ titleKey: null, items: [DASHBOARD_ITEM] }, ...GROUPS];
  return GROUPS.map((group, i) =>
    i === 0 ? { ...group, items: [group.items[0], DASHBOARD_ITEM, ...group.items.slice(1)] } : group,
  );
}

// Asosiy admin menyusi — boshqa hech narsa ko'rinmaydi.
const ADMIN_GROUPS = [
  {
    titleKey: 'nav.groupAdmin',
    items: [
      { to: '/stores', key: 'stores', icon: <StorefrontOutlined />, perm: null },
      { to: '/payments', key: 'payments', icon: <PaymentsOutlined />, perm: null },
    ],
  },
  {
    titleKey: 'nav.groupSystem',
    items: [{ to: '/settings', key: 'settings', icon: <SettingsOutlined />, perm: null }],
  },
];

function NavContent() {
  const { t } = useTranslation();
  const theme = useTheme();
  const location = useLocation();
  const canAny = useAuthStore((s) => s.canAny);
  const store = useAuthStore((s) => s.store);
  const user = useAuthStore((s) => s.user);
  const c = theme.palette.custom;

  const isAdmin = Boolean(user?.is_superadmin);
  const visible = (isAdmin ? ADMIN_GROUPS : storeGroups(Boolean(user?.is_owner))).map((group) => ({
    ...group,
    items: group.items.filter((item) => isAdmin || !item.perm || canAny(...item.perm)),
  })).filter((group) => group.items.length > 0);

  return (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* Brend */}
      <Box sx={{ px: 2.5, py: 2.25, display: 'flex', alignItems: 'center', gap: 1.5 }}>
        <Box
          sx={{
            width: 38,
            height: 38,
            borderRadius: '12px',
            display: 'grid',
            placeItems: 'center',
            background: `linear-gradient(135deg, ${c.accent}, ${c.info})`,
            color: '#03150E',
            fontWeight: 800,
            fontSize: 18,
            flexShrink: 0,
          }}
        >
          O
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={{ fontWeight: 700, fontSize: '0.98rem', lineHeight: 1.2 }} noWrap>
            {isAdmin ? t('app.name') : store?.name || t('app.name')}
          </Typography>
          <Typography variant="caption" noWrap sx={{ display: 'block' }}>
            {user?.is_superadmin
              ? t('stores.mainAdmin')
              : user?.is_owner
                ? t('auth.owner')
                : user?.role_title || t('team.worker')}
          </Typography>
        </Box>
      </Box>

      <Divider sx={{ borderColor: c.border }} />

      {/* Bo'limlar */}
      <Box sx={{ flexGrow: 1, overflowY: 'auto', py: 1 }}>
        {visible.map((group) => (
          <Box key={group.titleKey || 'top'} sx={{ mb: 0.5, pt: group.titleKey ? 0 : 0.75 }}>
            {group.titleKey && (
              <Typography
                variant="caption"
                sx={{
                  px: 2.5,
                  pt: 1.5,
                  pb: 0.75,
                  display: 'block',
                  fontSize: '0.68rem',
                  fontWeight: 700,
                  letterSpacing: '0.08em',
                  textTransform: 'uppercase',
                  color: c.textMuted,
                  opacity: 0.75,
                }}
              >
                {t(group.titleKey)}
              </Typography>
            )}

            <List disablePadding sx={{ px: 1.25 }}>
              {group.items.map((item) => {
                const active = item.exact
                  ? location.pathname === item.to
                  : location.pathname.startsWith(item.to);

                return (
                  <ListItemButton
                    key={item.to}
                    component={NavLink}
                    to={item.to}
                    sx={{
                      borderRadius: '11px',
                      mb: 0.25,
                      minHeight: 42,
                      px: 1.5,
                      color: active ? c.text : c.textMuted,
                      bgcolor: active ? `${c.accent}1A` : 'transparent',
                      // Faol bo'limni chap chekkadagi chiziq bilan
                      // belgilaymiz: fon rangi qorong'u mavzuda kuchsiz
                      // ko'rinadi, chiziq esa har doim aniq.
                      position: 'relative',
                      '&::before': active
                        ? {
                            content: '""',
                            position: 'absolute',
                            left: 0,
                            top: 10,
                            bottom: 10,
                            width: 3,
                            borderRadius: 3,
                            bgcolor: c.accent,
                          }
                        : undefined,
                      '&:hover': { bgcolor: active ? `${c.accent}26` : `${c.border}80` },
                    }}
                  >
                    <ListItemIcon
                      sx={{ minWidth: 34, color: active ? c.accent : 'inherit', '& svg': { fontSize: 20 } }}
                    >
                      {item.icon}
                    </ListItemIcon>
                    <ListItemText
                      primary={t(`nav.${item.key}`)}
                      primaryTypographyProps={{
                        fontSize: '0.88rem',
                        fontWeight: active ? 600 : 500,
                        noWrap: true,
                      }}
                    />
                  </ListItemButton>
                );
              })}
            </List>
          </Box>
        ))}
      </Box>

      {/* Tarif */}
      {store && !isAdmin && (
        <Box sx={{ p: 1.75, borderTop: `1px solid ${c.border}` }}>
          <Chip
            size="small"
            label={
              store.plan === 'trial'
                ? `Sinov · ${store.plan_expires_at || ''}`
                : store.is_premium
                  ? 'Premium'
                  : 'Bepul'
            }
            sx={{
              width: '100%',
              justifyContent: 'center',
              bgcolor: store.is_premium ? `${c.accent}1F` : `${c.border}80`,
              color: store.is_premium ? c.accent : c.textMuted,
              border: `1px solid ${store.is_premium ? `${c.accent}44` : c.border}`,
              fontSize: '0.72rem',
            }}
          />
        </Box>
      )}
    </Box>
  );
}

export default function SideNav() {
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'));
  const navOpen = useUiStore((s) => s.navOpen);
  const closeNav = useUiStore((s) => s.closeNav);
  const c = theme.palette.custom;

  const paperSx = {
    width: SIDENAV_WIDTH,
    boxSizing: 'border-box',
    bgcolor: c.surface,
    borderRight: `1px solid ${c.border}`,
    backgroundImage: 'none',
  };

  if (isMobile) {
    return (
      <Drawer
        open={navOpen}
        onClose={closeNav}
        // Mobil qurilmada oynani qayta chizish sekin — `keepMounted`
        // menyuni birinchi ochilishdan keyin xotirada qoldiradi.
        ModalProps={{ keepMounted: true }}
        PaperProps={{ sx: paperSx }}
      >
        <NavContent />
      </Drawer>
    );
  }

  return (
    <Drawer variant="permanent" PaperProps={{ sx: paperSx }} sx={{ width: SIDENAV_WIDTH, flexShrink: 0 }}>
      <NavContent />
    </Drawer>
  );
}
