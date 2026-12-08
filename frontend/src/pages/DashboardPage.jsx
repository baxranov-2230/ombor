import { useEffect, useState } from 'react';
import {
  Avatar,
  Box,
  Button,
  Chip,
  Divider,
  Grid,
  IconButton,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Tooltip,
  Typography,
  useTheme,
} from '@mui/material';
import {
  AccessTimeRounded,
  AccountBalanceWalletOutlined,
  AddShoppingCartOutlined,
  ArrowForwardRounded,
  AssessmentOutlined,
  CheckCircleOutlineRounded,
  ChevronRightRounded,
  FiberManualRecordRounded,
  Inventory2Outlined,
  LocalShippingOutlined,
  MenuBookOutlined,
  NotificationsNoneRounded,
  PointOfSaleOutlined,
  ReceiptLongOutlined,
  RefreshRounded,
  ShoppingBagOutlined,
  StorefrontOutlined,
  TrendingUpOutlined,
  VisibilityOutlined,
  WarningAmberRounded,
} from '@mui/icons-material';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip as ReTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import LoadingScreen from '../components/common/LoadingScreen';
import StatCard from '../components/common/StatCard';
import ReceiptDialog from '../components/sale/ReceiptDialog';
import { saleApi, settingsApi, statsApi } from '../api';
import { formatDateTime, money, percent, periodRange, qty as fmtQty, initials } from '../utils/format';
import { CATEGORY_COLORS } from '../theme';
import useAuthStore from '../store/authStore';

const PAYMENT_TONES = {
  cash: 'accent',
  card: 'info',
  transfer: 'violet',
  debt: 'warn',
  mixed: 'textMuted',
};

const RANK_BADGES = [
  { bg: '#FEF3C7', color: '#D97706', label: '#1' }, // Gold
  { bg: '#F1F5F9', color: '#64748B', label: '#2' }, // Silver
  { bg: '#FFEDD5', color: '#EA580C', label: '#3' }, // Bronze
];

/** Sonni silliq hisoblash komponenti */
function AnimatedNum({ value, duration = 900 }) {
  const str = String(value ?? '0').trim();
  const match = str.match(/^([0-9\s.,]+)(.*)$/);
  const numPart = match ? match[1].replace(/\s/g, '').replace(/,/g, '.') : str;
  const suffix = match ? match[2] : '';
  const target = parseFloat(numPart);
  const isNumeric = !isNaN(target) && isFinite(target);

  const [count, setCount] = useState(() => (isNumeric ? 0 : str));

  useEffect(() => {
    if (!isNumeric) {
      setCount(str);
      return;
    }

    const start = 0;
    const startTime = performance.now();

    const update = (now) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
      const current = start + (target - start) * ease;

      const formatted = Number.isInteger(target)
        ? Math.round(current).toLocaleString('ru-RU')
        : current.toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 2 });

      setCount(`${formatted}${suffix}`);

      if (progress < 1) {
        requestAnimationFrame(update);
      } else {
        const finalFormatted = Number.isInteger(target)
          ? target.toLocaleString('ru-RU')
          : target.toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 2 });
        setCount(`${finalFormatted}${suffix}`);
      }
    };

    const frameId = requestAnimationFrame(update);
    return () => cancelAnimationFrame(frameId);
  }, [str, target, isNumeric, duration, suffix]);

  return <>{count}</>;
}

export default function DashboardPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const isDark = theme.palette.mode === 'dark';

  const user = useAuthStore((s) => s.user);
  const can = useAuthStore((s) => s.can);
  const store = useAuthStore((s) => s.store);

  const [chartPeriod, setChartPeriod] = useState('week'); // today, week, month
  const [selectedSale, setSelectedSale] = useState(null);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const chartRange = periodRange(chartPeriod);

  // 1. Dashboard summary data
  const { data: dashData, isLoading: dashLoading, isRefetching } = useQuery({
    queryKey: ['dashboard'],
    queryFn: statsApi.dashboard,
    refetchInterval: 120_000,
  });

  // 2. Chart and breakdown stats
  const { data: statsData } = useQuery({
    queryKey: ['dashboard-stats', chartPeriod],
    queryFn: () =>
      statsApi.get({
        ...chartRange,
        group_by: chartPeriod === 'today' ? 'hour' : 'day',
      }),
  });

  // 3. Recent sales
  const { data: recentSales } = useQuery({
    queryKey: ['dashboard-recent-sales'],
    queryFn: () => saleApi.list({ size: 6 }),
  });

  // 4. Notifications
  const { data: notifications } = useQuery({
    queryKey: ['notifications', 'list'],
    queryFn: () => settingsApi.notifications({ size: 5 }),
  });

  if (dashLoading) return <LoadingScreen />;

  const d = dashData || {};
  const s = statsData || {};
  const kpi = s.kpi || {};

  // Kechagiga nisbatan o'zgarish
  const delta =
    Number(d.yesterday_revenue) > 0
      ? ((Number(d.today_revenue) - Number(d.yesterday_revenue)) / Number(d.yesterday_revenue)) * 100
      : null;

  // Diqqat talab qiladigan xabarlar
  const alerts = [
    d.out_of_stock_count > 0 && {
      tone: c.danger,
      title: 'Tugagan tovarlar',
      text: `${d.out_of_stock_count} ta tovar omborda butunlay tugagan`,
      to: '/products?out_of_stock=1',
      btnText: "Ko'rish",
    },
    d.low_stock_count > 0 && {
      tone: c.warn,
      title: 'Kam qolgan tovarlar',
      text: `${d.low_stock_count} ta tovar qoldig'i kritik chegaraga yetdi`,
      to: '/products?low_stock=1',
      btnText: 'Tekshirish',
    },
    d.new_orders > 0 && {
      tone: c.info,
      title: 'Yangi buyurtmalar',
      text: `${d.new_orders} ta yangi onlayn buyurtma qabul qilindi`,
      to: '/orders',
      btnText: 'Buyurtmalar',
    },
  ].filter(Boolean);

  const quickActions = [
    can('can_sell') && {
      icon: <PointOfSaleOutlined />,
      label: t('nav.sale'),
      sub: 'Yangi savdo cheki ochish',
      to: '/',
      color: c.accent,
    },
    can('can_add_product') && {
      icon: <AddShoppingCartOutlined />,
      label: t('product.add'),
      sub: 'Katalogga tovar qo‘shish',
      to: '/products',
      color: c.info,
    },
    can('can_stock_in') && {
      icon: <Inventory2Outlined />,
      label: t('nav.stockin'),
      sub: 'Omborga kirim qilish',
      to: '/stock-in',
      color: c.violet,
    },
    can('can_view_history') && {
      icon: <ReceiptLongOutlined />,
      label: t('nav.history'),
      sub: 'Cheklar va sotuvlar arxivi',
      to: '/history',
      color: c.warn,
    },
    can('can_view_statistics') && {
      icon: <AssessmentOutlined />,
      label: t('nav.stats'),
      sub: 'Tahlil va hisobotlar',
      to: '/dashboard?tab=stats',
      color: c.accent,
    },
    {
      icon: <MenuBookOutlined />,
      label: t('nav.debts'),
      sub: 'Nasiyalar va to‘lovlar',
      to: '/customers?tab=debts',
      color: c.danger,
    },
  ].filter(Boolean);

  // Grafik uchun ma'lumotlar
  const chartSeries = (s.series || []).map((point) => ({
    ...point,
    revenue: Number(point.revenue),
    profit: point.profit === null || point.profit === undefined ? null : Number(point.profit),
  }));

  // To'lov turlari
  const payments = (s.payments || []).map((slice) => ({
    ...slice,
    value: Number(slice.total),
  }));

  const chartTooltip = {
    contentStyle: {
      background: c.surfaceAlt,
      border: `1px solid ${c.border}`,
      borderRadius: 12,
      color: c.text,
      fontSize: 13,
      boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
    },
    labelStyle: { color: c.textMuted },
    formatter: (value) => money(value),
  };

  const handleRefreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard-recent-sales'] });
    queryClient.invalidateQueries({ queryKey: ['notifications'] });
  };

  const salesItems = recentSales?.items || [];
  const topProducts = (s.top_products || []).slice(0, 5);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2.5 }}>
      {/* ================= 1. ADMINA & WOWDASH HEADER ================= */}
      <Box
        className="animate-fade-up"
        sx={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 2,
        }}
      >
        <Box>
          {/* Breadcrumbs */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mb: 0.5 }}>
            <Typography variant="caption" sx={{ color: c.textMuted, fontWeight: 500, fontSize: '0.8rem' }}>
              Bosh sahifa
            </Typography>
            <ChevronRightRounded sx={{ fontSize: 16, color: c.textMuted }} />
            <Typography variant="caption" sx={{ color: c.accent, fontWeight: 600, fontSize: '0.8rem' }}>
              E-commerce Dashboard
            </Typography>
          </Box>

          <Typography variant="h1" sx={{ fontSize: { xs: '1.5rem', md: '1.85rem' }, fontWeight: 700 }}>
            {greeting(t)}, {user?.full_name?.split(' ')[0] || ''} 👋
          </Typography>
        </Box>

        {/* Action bar & Live badge */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25, flexWrap: 'wrap' }}>
          {/* Jonli indikator */}
          <Box
            sx={{
              display: 'flex',
              alignItems: 'center',
              gap: 0.75,
              px: 1.5,
              py: 0.65,
              borderRadius: '12px',
              bgcolor: `${c.accent}14`,
              border: `1px solid ${c.accent}33`,
            }}
          >
            <Box
              className="animate-pulse-glow"
              sx={{
                width: 8,
                height: 8,
                borderRadius: '50%',
                bgcolor: c.accent,
              }}
            />
            <Typography variant="caption" sx={{ fontWeight: 700, color: c.accent, fontSize: '0.76rem' }}>
              Jonli hisobot
            </Typography>
          </Box>

          <Box
            sx={{
              display: { xs: 'none', sm: 'flex' },
              alignItems: 'center',
              gap: 0.75,
              px: 1.5,
              py: 0.75,
              borderRadius: '12px',
              bgcolor: c.surface,
              border: `1px solid ${c.border}`,
            }}
          >
            <AccessTimeRounded sx={{ fontSize: 17, color: c.textMuted }} />
            <Typography variant="caption" sx={{ fontWeight: 600, color: c.text }}>
              {new Date().toLocaleDateString('uz-UZ', { day: 'numeric', month: 'short', year: 'numeric' })}
            </Typography>
          </Box>

          <Tooltip title="Yangilash">
            <IconButton
              onClick={handleRefreshAll}
              sx={{
                bgcolor: c.surface,
                border: `1px solid ${c.border}`,
                color: c.textMuted,
                borderRadius: '12px',
                transition: 'all 0.25s ease',
                '&:hover': { bgcolor: c.surfaceAlt, color: c.text, transform: 'rotate(180deg)' },
              }}
            >
              <RefreshRounded sx={{ fontSize: 20, animation: isRefetching ? 'spinSlow 1s linear infinite' : 'none' }} />
            </IconButton>
          </Tooltip>

          {can('can_sell') && (
            <Button
              variant="contained"
              onClick={() => navigate('/')}
              startIcon={<PointOfSaleOutlined />}
              sx={{
                borderRadius: '12px',
                bgcolor: c.accent,
                color: '#03150E',
                fontWeight: 700,
                px: 2.25,
                boxShadow: `0 4px 14px 0 ${c.accent}55`,
                transition: 'all 0.25s ease',
                '&:hover': { bgcolor: c.accentHover, transform: 'translateY(-2px)' },
              }}
            >
              Kassa (POS)
            </Button>
          )}
        </Box>
      </Box>

      {/* ================= 2. DIQQAT TALAB OGOHLANTIRISHLAR ================= */}
      {alerts.length > 0 && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
          {alerts.map((alert, i) => (
            <Paper
              key={alert.text}
              className="animate-fade-up"
              sx={{
                p: { xs: 1.5, sm: 2 },
                borderRadius: '14px',
                bgcolor: `${alert.tone}12`,
                border: `1px solid ${alert.tone}3D`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: 1.5,
                animationDelay: `${i * 60}ms`,
                transition: 'all 0.25s ease',
                '&:hover': { transform: 'translateX(4px)' },
              }}
            >
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
                <Box
                  sx={{
                    width: 38,
                    height: 38,
                    borderRadius: '10px',
                    bgcolor: `${alert.tone}22`,
                    color: alert.tone,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    flexShrink: 0,
                  }}
                >
                  <WarningAmberRounded sx={{ fontSize: 22 }} />
                </Box>
                <Box>
                  <Typography sx={{ fontWeight: 700, fontSize: '0.9rem', color: c.text }}>
                    {alert.title}
                  </Typography>
                  <Typography variant="caption" sx={{ color: c.textMuted }}>
                    {alert.text}
                  </Typography>
                </Box>
              </Box>
              <Button
                size="small"
                variant="outlined"
                onClick={() => navigate(alert.to)}
                endIcon={<ArrowForwardRounded sx={{ fontSize: 16 }} />}
                sx={{
                  borderColor: `${alert.tone}66`,
                  color: alert.tone,
                  borderRadius: '10px',
                  fontWeight: 600,
                  fontSize: '0.8rem',
                  '&:hover': { bgcolor: `${alert.tone}22`, borderColor: alert.tone },
                }}
              >
                {alert.btnText}
              </Button>
            </Paper>
          ))}
        </Box>
      )}

      {/* ================= 3. ANIMATED KPI STAT CARDS ================= */}
      <Grid container spacing={2}>
        <Grid item xs={12} sm={6} lg={3}>
          <StatCard
            label={t('dashboard.todayRevenue')}
            value={money(d.today_revenue)}
            unit={store?.currency}
            icon={<TrendingUpOutlined />}
            color={c.accent}
            delta={delta}
            deltaLabel={t('stats.vsYesterday')}
            animationDelay={50}
          />
        </Grid>

        <Grid item xs={12} sm={6} lg={3}>
          <StatCard
            label={t('dashboard.todayReceipts')}
            value={`${d.today_receipts || 0} ta`}
            icon={<ReceiptLongOutlined />}
            color={c.info}
            animationDelay={100}
          />
        </Grid>

        <Grid item xs={12} sm={6} lg={3}>
          <StatCard
            label={t('dashboard.customerDebt')}
            value={money(d.debt_total)}
            unit={store?.currency}
            icon={<MenuBookOutlined />}
            color={c.warn}
            onClick={() => navigate('/customers?tab=debts')}
            animationDelay={150}
          />
        </Grid>

        <Grid item xs={12} sm={6} lg={3}>
          <StatCard
            label={t('dashboard.supplierDebt')}
            value={money(d.supplier_debt_total)}
            unit={store?.currency}
            icon={<LocalShippingOutlined />}
            color={c.violet}
            onClick={() => navigate('/suppliers')}
            animationDelay={200}
          />
        </Grid>

        {d.today_profit !== null && d.today_profit !== undefined && (
          <Grid item xs={12} sm={6} lg={3}>
            <StatCard
              label={t('stats.profit')}
              value={money(d.today_profit)}
              unit={store?.currency}
              icon={<AccountBalanceWalletOutlined />}
              color={c.accent}
              animationDelay={250}
            />
          </Grid>
        )}

        {d.new_orders > 0 && (
          <Grid item xs={12} sm={6} lg={3}>
            <StatCard
              label={t('dashboard.newOrders')}
              value={`${d.new_orders} ta`}
              icon={<ShoppingBagOutlined />}
              color={c.info}
              onClick={() => navigate('/orders')}
              animationDelay={300}
            />
          </Grid>
        )}
      </Grid>

      {/* ================= 4. ANALYTICS & BREAKDOWN ================= */}
      <Grid container spacing={2.5}>
        {/* Savdo dinamikasi grafigi (Area Chart) */}
        <Grid item xs={12} lg={8}>
          <Paper
            className="animate-fade-up"
            sx={{
              p: { xs: 2, sm: 2.5 },
              borderRadius: '16px',
              bgcolor: c.surface,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              border: `1px solid ${c.border}`,
              boxShadow: isDark ? '0 4px 20px rgba(0,0,0,0.2)' : '0 2px 12px rgba(0,0,0,0.04)',
              animationDelay: '150ms',
            }}
          >
            {/* Header + Period Switcher */}
            <Box
              sx={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 1.5,
                mb: 2.5,
              }}
            >
              <Box>
                <Typography variant="h3" sx={{ fontSize: '1.15rem', fontWeight: 700 }}>
                  Savdo va daromad dinamikasi
                </Typography>
                <Typography variant="caption" sx={{ color: c.textMuted }}>
                  Tushum va buyurtmalar o‘sish ko‘rsatkichi
                </Typography>
              </Box>

              <Box sx={{ display: 'flex', gap: 0.75, bgcolor: c.surfaceAlt, p: 0.5, borderRadius: '10px' }}>
                {[
                  { key: 'today', label: 'Bugun' },
                  { key: 'week', label: '7 kun' },
                  { key: 'month', label: '30 kun' },
                ].map((tab) => (
                  <Button
                    key={tab.key}
                    size="small"
                    onClick={() => setChartPeriod(tab.key)}
                    sx={{
                      borderRadius: '8px',
                      px: 1.5,
                      py: 0.5,
                      minHeight: 30,
                      fontSize: '0.78rem',
                      fontWeight: chartPeriod === tab.key ? 700 : 500,
                      bgcolor: chartPeriod === tab.key ? c.surface : 'transparent',
                      color: chartPeriod === tab.key ? c.accent : c.textMuted,
                      boxShadow: chartPeriod === tab.key && !isDark ? '0 2px 6px rgba(0,0,0,0.06)' : 'none',
                      transition: 'all 0.2s cubic-bezier(0.16, 1, 0.3, 1)',
                      '&:hover': { bgcolor: chartPeriod === tab.key ? c.surface : `${c.border}55` },
                    }}
                  >
                    {tab.label}
                  </Button>
                ))}
              </Box>
            </Box>

            {/* Mini summary indicators with AnimatedNum */}
            <Box
              sx={{
                display: 'flex',
                gap: { xs: 2, sm: 4 },
                flexWrap: 'wrap',
                pb: 2,
                mb: 2,
                borderBottom: `1px solid ${c.border}`,
              }}
            >
              <Box>
                <Typography variant="caption" sx={{ color: c.textMuted, fontSize: '0.72rem', textTransform: 'uppercase' }}>
                  Davr tushumi
                </Typography>
                <Typography sx={{ fontWeight: 700, fontSize: '1.25rem' }} className="num">
                  <AnimatedNum value={money(kpi.revenue || 0)} />{' '}
                  <span style={{ fontSize: '0.8rem', fontWeight: 500, color: c.textMuted }}>{store?.currency}</span>
                </Typography>
              </Box>

              <Box>
                <Typography variant="caption" sx={{ color: c.textMuted, fontSize: '0.72rem', textTransform: 'uppercase' }}>
                  Jami cheklar
                </Typography>
                <Typography sx={{ fontWeight: 700, fontSize: '1.25rem' }} className="num">
                  <AnimatedNum value={kpi.receipts || 0} />{' '}
                  <span style={{ fontSize: '0.8rem', fontWeight: 500, color: c.textMuted }}>ta</span>
                </Typography>
              </Box>

              <Box>
                <Typography variant="caption" sx={{ color: c.textMuted, fontSize: '0.72rem', textTransform: 'uppercase' }}>
                  O‘rtacha chek
                </Typography>
                <Typography sx={{ fontWeight: 700, fontSize: '1.25rem' }} className="num">
                  <AnimatedNum value={money(kpi.avg_receipt || 0)} />{' '}
                  <span style={{ fontSize: '0.8rem', fontWeight: 500, color: c.textMuted }}>{store?.currency}</span>
                </Typography>
              </Box>

              {kpi.profit !== null && kpi.profit !== undefined && (
                <Box>
                  <Typography variant="caption" sx={{ color: c.textMuted, fontSize: '0.72rem', textTransform: 'uppercase' }}>
                    Foyda
                  </Typography>
                  <Typography sx={{ fontWeight: 700, fontSize: '1.25rem', color: c.accent }} className="num">
                    <AnimatedNum value={money(kpi.profit)} />{' '}
                    <span style={{ fontSize: '0.8rem', fontWeight: 500, color: c.textMuted }}>{store?.currency}</span>
                  </Typography>
                </Box>
              )}
            </Box>

            {/* Recharts Area Chart with Transition */}
            <Box sx={{ height: 290, width: '100%', flexGrow: 1 }}>
              {chartSeries.length === 0 ? (
                <Box sx={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Typography variant="body2" sx={{ color: c.textMuted }}>
                    {t('stats.noData')}
                  </Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    key={`chart-area-${chartPeriod}`}
                    data={chartSeries}
                    margin={{ top: 10, right: 10, left: -10, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="adminaRevFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={c.accent} stopOpacity={0.4} />
                        <stop offset="100%" stopColor={c.accent} stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id="adminaProfitFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={c.info} stopOpacity={0.3} />
                        <stop offset="100%" stopColor={c.info} stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke={c.border} vertical={false} />
                    <XAxis dataKey="label" stroke={c.textMuted} fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis
                      stroke={c.textMuted}
                      fontSize={12}
                      tickLine={false}
                      axisLine={false}
                      tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v)}
                    />
                    <ReTooltip {...chartTooltip} />
                    <Area
                      type="monotone"
                      dataKey="revenue"
                      name={t('stats.revenue')}
                      stroke={c.accent}
                      strokeWidth={2.5}
                      fill="url(#adminaRevFill)"
                      isAnimationActive={true}
                      animationDuration={1100}
                      animationEasing="ease-out"
                    />
                    {kpi.profit !== null && kpi.profit !== undefined && (
                      <Area
                        type="monotone"
                        dataKey="profit"
                        name={t('stats.profit')}
                        stroke={c.info}
                        strokeWidth={2}
                        fill="url(#adminaProfitFill)"
                        isAnimationActive={true}
                        animationDuration={1100}
                        animationEasing="ease-out"
                      />
                    )}
                    <Legend wrapperStyle={{ fontSize: 12, color: c.textMuted, paddingTop: 10 }} />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </Box>
          </Paper>
        </Grid>

        {/* To'lov turlari taqsimoti (Donut Chart) */}
        <Grid item xs={12} lg={4}>
          <Paper
            className="animate-fade-up"
            sx={{
              p: { xs: 2, sm: 2.5 },
              borderRadius: '16px',
              bgcolor: c.surface,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              border: `1px solid ${c.border}`,
              boxShadow: isDark ? '0 4px 20px rgba(0,0,0,0.2)' : '0 2px 12px rgba(0,0,0,0.04)',
              animationDelay: '200ms',
            }}
          >
            <Box>
              <Typography variant="h3" sx={{ fontSize: '1.15rem', fontWeight: 700, mb: 0.5 }}>
                {t('stats.byPayment')}
              </Typography>
              <Typography variant="caption" sx={{ color: c.textMuted }}>
                To‘lov usullari ulushi
              </Typography>
            </Box>

            <Box sx={{ height: 210, my: 1 }}>
              {payments.length === 0 ? (
                <Box sx={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Typography variant="body2" sx={{ color: c.textMuted }}>
                    {t('stats.noData')}
                  </Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart key={`pie-${chartPeriod}`}>
                    <Pie
                      data={payments}
                      dataKey="value"
                      nameKey="payment_type"
                      innerRadius={55}
                      outerRadius={80}
                      paddingAngle={4}
                      isAnimationActive={true}
                      animationDuration={1000}
                      animationEasing="ease-out"
                    >
                      {payments.map((entry, i) => (
                        <Cell key={entry.payment_type} fill={CATEGORY_COLORS[i % CATEGORY_COLORS.length]} />
                      ))}
                    </Pie>
                    <ReTooltip {...chartTooltip} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </Box>

            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
              {payments.map((p, i) => (
                <Box
                  key={p.payment_type}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    p: 0.75,
                    borderRadius: '10px',
                    bgcolor: c.surfaceAlt,
                    transition: 'all 0.2s ease',
                    '&:hover': {
                      transform: 'translateX(4px)',
                      bgcolor: `${CATEGORY_COLORS[i % CATEGORY_COLORS.length]}18`,
                    },
                  }}
                >
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <Box
                      sx={{
                        width: 10,
                        height: 10,
                        borderRadius: '3px',
                        bgcolor: CATEGORY_COLORS[i % CATEGORY_COLORS.length],
                      }}
                    />
                    <Typography variant="body2" sx={{ fontWeight: 600, fontSize: '0.85rem' }}>
                      {t(`sale.${p.payment_type}`)}
                    </Typography>
                  </Box>

                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <Typography variant="body2" className="num" sx={{ fontWeight: 700 }}>
                      <AnimatedNum value={money(p.total)} />
                    </Typography>
                    <Chip
                      size="small"
                      label={percent(p.percent)}
                      sx={{
                        height: 20,
                        fontSize: '0.7rem',
                        fontWeight: 700,
                        bgcolor: `${CATEGORY_COLORS[i % CATEGORY_COLORS.length]}1F`,
                        color: CATEGORY_COLORS[i % CATEGORY_COLORS.length],
                      }}
                    />
                  </Box>
                </Box>
              ))}
            </Box>
          </Paper>
        </Grid>
      </Grid>

      {/* ================= 5. RECENT ORDERS & TOP PRODUCTS ================= */}
      <Grid container spacing={2.5}>
        {/* So'nggi savdo cheklari jadvali */}
        <Grid item xs={12} lg={8}>
          <Paper
            className="animate-fade-up"
            sx={{
              p: { xs: 2, sm: 2.5 },
              borderRadius: '16px',
              bgcolor: c.surface,
              border: `1px solid ${c.border}`,
              boxShadow: isDark ? '0 4px 20px rgba(0,0,0,0.2)' : '0 2px 12px rgba(0,0,0,0.04)',
              animationDelay: '250ms',
            }}
          >
            <Box
              sx={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                mb: 2,
              }}
            >
              <Box>
                <Typography variant="h3" sx={{ fontSize: '1.15rem', fontWeight: 700 }}>
                  So‘nggi savdo cheklari
                </Typography>
                <Typography variant="caption" sx={{ color: c.textMuted }}>
                  Kassadan o‘tgan so‘nggi tranzaksiyalar
                </Typography>
              </Box>

              <Button
                size="small"
                onClick={() => navigate('/history')}
                endIcon={<ArrowForwardRounded sx={{ fontSize: 16 }} />}
                sx={{
                  color: c.accent,
                  fontWeight: 600,
                  fontSize: '0.82rem',
                  transition: 'all 0.2s ease',
                  '&:hover': { transform: 'translateX(3px)' },
                }}
              >
                Barchasi
              </Button>
            </Box>

            <Box sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Chek №</TableCell>
                    <TableCell>Mijoz / Kassir</TableCell>
                    <TableCell>Vaqt</TableCell>
                    <TableCell>To‘lov turi</TableCell>
                    <TableCell align="right">Summa</TableCell>
                    <TableCell align="center">Amal</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {salesItems.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} align="center" sx={{ py: 3, color: c.textMuted }}>
                        Hozircha savdolar mavjud emas
                      </TableCell>
                    </TableRow>
                  ) : (
                    salesItems.map((sale) => {
                      const tone = c[PAYMENT_TONES[sale.payment_type] || 'textMuted'];
                      return (
                        <TableRow
                          key={sale.id}
                          hover
                          sx={{
                            cursor: 'pointer',
                            transition: 'all 0.2s ease',
                            '&:hover': { bgcolor: `${c.accent}0F` },
                            '&:last-child td': { border: 0 },
                          }}
                          onClick={() => saleApi.get(sale.id).then(setSelectedSale)}
                        >
                          <TableCell className="num" sx={{ fontWeight: 700, color: c.accent }}>
                            №{sale.receipt_no}
                          </TableCell>

                          <TableCell>
                            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                              <Avatar
                                sx={{
                                  width: 28,
                                  height: 28,
                                  fontSize: '0.72rem',
                                  fontWeight: 700,
                                  bgcolor: `${c.info}22`,
                                  color: c.info,
                                }}
                              >
                                {initials(sale.customer_name || sale.seller_name || 'S')}
                              </Avatar>
                              <Box>
                                <Typography sx={{ fontSize: '0.84rem', fontWeight: 600 }} noWrap>
                                  {sale.customer_name || 'Umumiy mijoz'}
                                </Typography>
                                <Typography variant="caption" sx={{ color: c.textMuted, fontSize: '0.7rem' }}>
                                  {sale.seller_name || 'Kassir'}
                                </Typography>
                              </Box>
                            </Box>
                          </TableCell>

                          <TableCell sx={{ fontSize: '0.8rem', color: c.textMuted }}>
                            {formatDateTime(sale.created_at)}
                          </TableCell>

                          <TableCell>
                            <Chip
                              size="small"
                              label={t(`sale.${sale.payment_type}`)}
                              sx={{
                                bgcolor: `${tone}1F`,
                                color: tone,
                                border: `1px solid ${tone}44`,
                                fontWeight: 600,
                                fontSize: '0.72rem',
                              }}
                            />
                            {Number(sale.debt_remaining) > 0 && (
                              <Chip
                                size="small"
                                label={`Qarz: ${money(sale.debt_remaining)}`}
                                sx={{ ml: 0.5, bgcolor: `${c.warn}1F`, color: c.warn, fontSize: '0.7rem' }}
                              />
                            )}
                          </TableCell>

                          <TableCell align="right" className="num" sx={{ fontWeight: 700, fontSize: '0.9rem' }}>
                            {money(sale.total)} <span style={{ fontSize: '0.75rem', color: c.textMuted }}>{store?.currency}</span>
                          </TableCell>

                          <TableCell align="center">
                            <Tooltip title="Chekni ko‘rish">
                              <IconButton
                                size="small"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  saleApi.get(sale.id).then(setSelectedSale);
                                }}
                                sx={{
                                  color: c.textMuted,
                                  transition: 'all 0.2s ease',
                                  '&:hover': { color: c.accent, transform: 'scale(1.15)' },
                                }}
                              >
                                <VisibilityOutlined fontSize="small" />
                              </IconButton>
                            </Tooltip>
                          </TableCell>
                        </TableRow>
                      );
                    })
                  )}
                </TableBody>
              </Table>
            </Box>
          </Paper>
        </Grid>

        {/* Eng ko'p sotilgan tovarlar (Top Selling Products) */}
        <Grid item xs={12} lg={4}>
          <Paper
            className="animate-fade-up"
            sx={{
              p: { xs: 2, sm: 2.5 },
              borderRadius: '16px',
              bgcolor: c.surface,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              border: `1px solid ${c.border}`,
              boxShadow: isDark ? '0 4px 20px rgba(0,0,0,0.2)' : '0 2px 12px rgba(0,0,0,0.04)',
              animationDelay: '300ms',
            }}
          >
            <Box sx={{ mb: 2 }}>
              <Typography variant="h3" sx={{ fontSize: '1.15rem', fontWeight: 700, mb: 0.5 }}>
                {t('stats.topProducts')}
              </Typography>
              <Typography variant="caption" sx={{ color: c.textMuted }}>
                Eng ommabop mahsulotlar reytingi
              </Typography>
            </Box>

            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.75, flexGrow: 1 }}>
              {topProducts.length === 0 ? (
                <Box sx={{ py: 4, textAlign: 'center', color: c.textMuted }}>
                  <StorefrontOutlined sx={{ fontSize: 32, opacity: 0.4, mb: 1 }} />
                  <Typography variant="body2">{t('stats.noData')}</Typography>
                </Box>
              ) : (
                topProducts.map((p, i) => {
                  const badge = RANK_BADGES[i] || { bg: `${c.border}66`, color: c.textMuted, label: `#${i + 1}` };
                  const maxRev = Number(topProducts[0]?.revenue) || 1;
                  const percentVal = Math.min(100, Math.round((Number(p.revenue) / maxRev) * 100));

                  return (
                    <Box
                      key={p.product_id || p.name}
                      sx={{
                        p: 0.5,
                        borderRadius: '10px',
                        transition: 'all 0.25s ease',
                        '&:hover': { transform: 'translateX(3px)' },
                      }}
                    >
                      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 0.75 }}>
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, minWidth: 0 }}>
                          <Box
                            sx={{
                              width: 24,
                              height: 24,
                              borderRadius: '6px',
                              bgcolor: badge.bg,
                              color: badge.color,
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                              fontSize: '0.72rem',
                              fontWeight: 800,
                              flexShrink: 0,
                            }}
                          >
                            {badge.label}
                          </Box>
                          <Typography variant="body2" sx={{ fontWeight: 600, fontSize: '0.85rem' }} noWrap>
                            {p.name}
                          </Typography>
                        </Box>
                        <Typography variant="body2" className="num" sx={{ fontWeight: 700, fontSize: '0.88rem' }}>
                          <AnimatedNum value={money(p.revenue)} />
                        </Typography>
                      </Box>

                      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 1 }}>
                        <Box
                          sx={{
                            flexGrow: 1,
                            height: 6,
                            borderRadius: 3,
                            bgcolor: `${c.border}66`,
                            overflow: 'hidden',
                          }}
                        >
                          <Box
                            sx={{
                              height: '100%',
                              width: mounted ? `${percentVal}%` : '0%',
                              bgcolor: CATEGORY_COLORS[i % CATEGORY_COLORS.length],
                              borderRadius: 3,
                              transition: 'width 1.2s cubic-bezier(0.16, 1, 0.3, 1)',
                            }}
                          />
                        </Box>
                        <Typography variant="caption" sx={{ color: c.textMuted, fontSize: '0.72rem' }}>
                          {fmtQty(p.qty)} dona
                        </Typography>
                      </Box>
                    </Box>
                  );
                })
              )}
            </Box>

            <Button
              fullWidth
              size="small"
              onClick={() => navigate('/dashboard?tab=stats')}
              endIcon={<ArrowForwardRounded sx={{ fontSize: 16 }} />}
              sx={{
                mt: 2,
                borderRadius: '10px',
                bgcolor: c.surfaceAlt,
                color: c.text,
                fontWeight: 600,
                fontSize: '0.8rem',
                transition: 'all 0.2s ease',
                '&:hover': { bgcolor: `${c.accent}1F`, color: c.accent, transform: 'translateY(-2px)' },
              }}
            >
              Barcha statistika
            </Button>
          </Paper>
        </Grid>
      </Grid>

      {/* ================= 6. QUICK ACTIONS & NOTIFICATIONS ================= */}
      <Grid container spacing={2.5}>
        {/* Tezkor amallar */}
        <Grid item xs={12} md={7}>
          <Paper
            className="animate-fade-up"
            sx={{
              p: { xs: 2, sm: 2.5 },
              borderRadius: '16px',
              bgcolor: c.surface,
              height: '100%',
              border: `1px solid ${c.border}`,
              boxShadow: isDark ? '0 4px 20px rgba(0,0,0,0.2)' : '0 2px 12px rgba(0,0,0,0.04)',
              animationDelay: '350ms',
            }}
          >
            <Typography variant="h3" sx={{ fontSize: '1.15rem', fontWeight: 700, mb: 0.5 }}>
              {t('dashboard.quickActions')}
            </Typography>
            <Typography variant="caption" sx={{ color: c.textMuted, display: 'block', mb: 2 }}>
              Keng qo‘llaniladigan bo‘limlar va operatsiyalar
            </Typography>

            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)' }, gap: 1.5 }}>
              {quickActions.map((action, i) => (
                <Paper
                  key={action.to + action.label}
                  onClick={() => navigate(action.to)}
                  className="animate-fade-up"
                  sx={{
                    p: 1.75,
                    borderRadius: '14px',
                    bgcolor: c.surfaceAlt,
                    border: `1px solid ${c.border}`,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 1.5,
                    animationDelay: `${350 + i * 50}ms`,
                    transition: 'all 0.25s cubic-bezier(0.16, 1, 0.3, 1)',
                    '&:hover': {
                      transform: 'translateY(-3px) scale(1.01)',
                      borderColor: action.color,
                      boxShadow: `0 8px 20px ${action.color}25`,
                      '& .action-icon': {
                        transform: 'scale(1.1) rotate(5deg)',
                        bgcolor: `${action.color}33`,
                      },
                    },
                  }}
                >
                  <Box
                    className="action-icon"
                    sx={{
                      width: 44,
                      height: 44,
                      borderRadius: '12px',
                      bgcolor: `${action.color}1F`,
                      color: action.color,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      flexShrink: 0,
                      transition: 'all 0.25s ease',
                    }}
                  >
                    {action.icon}
                  </Box>
                  <Box sx={{ minWidth: 0 }}>
                    <Typography sx={{ fontWeight: 700, fontSize: '0.88rem' }} noWrap>
                      {action.label}
                    </Typography>
                    <Typography variant="caption" sx={{ color: c.textMuted, fontSize: '0.72rem' }} noWrap>
                      {action.sub}
                    </Typography>
                  </Box>
                </Paper>
              ))}
            </Box>
          </Paper>
        </Grid>

        {/* Bildirishnomalar va tizim faolligi */}
        <Grid item xs={12} md={5}>
          <Paper
            className="animate-fade-up"
            sx={{
              p: { xs: 2, sm: 2.5 },
              borderRadius: '16px',
              bgcolor: c.surface,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              border: `1px solid ${c.border}`,
              boxShadow: isDark ? '0 4px 20px rgba(0,0,0,0.2)' : '0 2px 12px rgba(0,0,0,0.04)',
              animationDelay: '400ms',
            }}
          >
            <Box>
              <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 0.5 }}>
                <Typography variant="h3" sx={{ fontSize: '1.15rem', fontWeight: 700 }}>
                  Bildirishnomalar
                </Typography>
                <Chip
                  size="small"
                  label={`${notifications?.items?.length || 0} ta`}
                  sx={{ bgcolor: `${c.info}1F`, color: c.info, fontWeight: 700, height: 22 }}
                />
              </Box>
              <Typography variant="caption" sx={{ color: c.textMuted, display: 'block', mb: 2 }}>
                Tizimdagi so‘nggi muhim xabarlar
              </Typography>

              {(notifications?.items || []).length === 0 ? (
                <Box sx={{ py: 4, textAlign: 'center', color: c.textMuted }}>
                  <NotificationsNoneRounded sx={{ fontSize: 32, opacity: 0.4, mb: 1 }} />
                  <Typography variant="body2">{t('common.empty')}</Typography>
                </Box>
              ) : (
                <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
                  {notifications.items.map((n) => (
                    <Box
                      key={n.id}
                      onClick={() => n.link && navigate(`/${n.link}`)}
                      sx={{
                        p: 1.25,
                        borderRadius: '12px',
                        bgcolor: n.is_read ? c.surfaceAlt : `${c.info}12`,
                        border: `1px solid ${n.is_read ? c.border : `${c.info}33`}`,
                        cursor: n.link ? 'pointer' : 'default',
                        display: 'flex',
                        alignItems: 'flex-start',
                        gap: 1.25,
                        transition: 'all 0.2s ease',
                        '&:hover': n.link
                          ? { borderColor: c.info, transform: 'translateX(3px)', bgcolor: `${c.info}1C` }
                          : undefined,
                      }}
                    >
                      <Box
                        sx={{
                          width: 8,
                          height: 8,
                          borderRadius: '50%',
                          bgcolor: n.is_read ? c.textMuted : c.info,
                          mt: 0.75,
                          flexShrink: 0,
                        }}
                      />
                      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                        <Typography sx={{ fontWeight: 600, fontSize: '0.84rem' }} noWrap>
                          {n.title}
                        </Typography>
                        {n.body && (
                          <Typography variant="caption" sx={{ display: 'block', color: c.textMuted, fontSize: '0.75rem' }}>
                            {n.body}
                          </Typography>
                        )}
                        <Typography variant="caption" sx={{ opacity: 0.6, fontSize: '0.68rem', mt: 0.25, display: 'block' }}>
                          {formatDateTime(n.created_at)}
                        </Typography>
                      </Box>
                    </Box>
                  ))}
                </Box>
              )}
            </Box>

            <Button
              fullWidth
              size="small"
              onClick={() => navigate('/settings')}
              sx={{
                mt: 2,
                borderRadius: '10px',
                bgcolor: c.surfaceAlt,
                color: c.textMuted,
                fontSize: '0.78rem',
                fontWeight: 600,
                transition: 'all 0.2s ease',
                '&:hover': { bgcolor: `${c.border}88`, color: c.text, transform: 'translateY(-1px)' },
              }}
            >
              Sozlamalar va bildirishnomalar
            </Button>
          </Paper>
        </Grid>
      </Grid>

      {/* Chekni ko'rish modali */}
      <ReceiptDialog
        sale={selectedSale}
        store={store}
        open={Boolean(selectedSale)}
        onClose={() => setSelectedSale(null)}
      />
    </Box>
  );
}

/** Kun vaqtiga qarab salomlashish */
function greeting(t) {
  const hour = new Date().getHours();
  if (hour < 6) return 'Xayrli tun';
  if (hour < 12) return 'Xayrli tong';
  if (hour < 18) return 'Xayrli kun';
  return 'Xayrli kech';
}

