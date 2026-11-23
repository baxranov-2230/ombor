/**
 * Statistika.
 *
 * Butun ekran BITTA so'rovdan chiziladi (`/stats`): davr bo'yicha
 * ko'rsatkichlar, grafik va uchta kesim. Har bir blok uchun alohida
 * so'rov yuborilsa, ular bir xil jadvallarni bir xil shart bo'yicha
 * qayta-qayta skanerlardi.
 *
 * Foydaga tegishli hamma narsa `can_view_profit` ruxsatisiz backenddan
 * NULL bo'lib keladi — bu yerda shunchaki ko'rsatilmaydi.
 */
import { useState } from 'react';
import {
  Box,
  Chip,
  Grid,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
  useTheme,
} from '@mui/material';
import {
  AccountBalanceWalletOutlined,
  MoneyOffOutlined,
  ReceiptLongOutlined,
  ShoppingCartOutlined,
  TrendingUpOutlined,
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
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';

import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import StatCard from '../components/common/StatCard';
import { statsApi } from '../api';
import { money, percent, periodRange, qty as fmtQty } from '../utils/format';
import { CATEGORY_COLORS } from '../theme';
import useAuthStore from '../store/authStore';

const PERIODS = ['today', 'yesterday', 'week', 'month', 'quarter', 'year'];

export default function StatsPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;
  const store = useAuthStore((s) => s.store);

  const [period, setPeriod] = useState('month');
  const range = periodRange(period);

  const { data, isLoading } = useQuery({
    queryKey: ['stats', period],
    queryFn: () =>
      statsApi.get({
        ...range,
        // Bir kunlik davrda kunlik ustunlar bitta ustun bo'lib
        // qolardi — soatlik guruhlash ma'noliroq.
        group_by: period === 'today' || period === 'yesterday' ? 'hour' : 'day',
      }),
  });

  if (isLoading) return <LoadingScreen />;

  const kpi = data?.kpi || {};
  const showProfit = kpi.profit !== null && kpi.profit !== undefined;
  const hasData = kpi.receipts > 0;

  // Pul qiymatlari serverdan SATR bo'lib keladi — `Decimal` JSON'da
  // shunday serializatsiya qilinadi va bu to'g'ri: float yaxlitlashda
  // tiyinlarni yo'qotadi. Lekin recharts son kutadi va satrni NaN deb
  // hisoblaydi — grafik bo'sh chiqadi. Shuning uchun faqat CHIZISH
  // uchun aylantiramiz; ko'rsatiladigan summalar satrligicha qoladi.
  const series = (data?.series || []).map((point) => ({
    ...point,
    revenue: Number(point.revenue),
    profit: point.profit === null || point.profit === undefined ? null : Number(point.profit),
  }));

  const payments = (data?.payments || []).map((slice) => ({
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
    },
    labelStyle: { color: c.textMuted },
    formatter: (value) => money(value),
  };

  return (
    <Box>
      <PageHeader
        title={t('nav.stats')}
        subtitle={`${range.date_from} — ${range.date_to}`}
        actions={
          <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap' }}>
            {PERIODS.map((p) => (
              <Chip
                key={p}
                label={t(`stats.${p}`)}
                onClick={() => setPeriod(p)}
                sx={{
                  cursor: 'pointer',
                  bgcolor: period === p ? `${c.accent}26` : c.surface,
                  color: period === p ? c.accent : c.textMuted,
                  border: `1px solid ${period === p ? `${c.accent}66` : c.border}`,
                }}
              />
            ))}
          </Box>
        }
      />

      {!hasData ? (
        <EmptyState title={t('stats.noData')} hint={t('stats.period')} />
      ) : (
        <>
          {/* Ko'rsatkichlar */}
          <Grid container spacing={2} sx={{ mb: 2.5 }}>
            <Grid item xs={6} md={3}>
              <StatCard
                label={t('stats.revenue')}
                value={money(kpi.revenue)}
                unit={store?.currency}
                icon={<TrendingUpOutlined />}
                color={c.accent}
              />
            </Grid>
            <Grid item xs={6} md={3}>
              <StatCard
                label={t('stats.receipts')}
                value={kpi.receipts}
                icon={<ReceiptLongOutlined />}
                color={c.info}
              />
            </Grid>
            <Grid item xs={6} md={3}>
              <StatCard
                label={t('stats.avgReceipt')}
                value={money(kpi.avg_receipt)}
                unit={store?.currency}
                icon={<ShoppingCartOutlined />}
                color={c.violet}
              />
            </Grid>
            <Grid item xs={6} md={3}>
              <StatCard
                label={t('stats.itemsSold')}
                value={fmtQty(kpi.items_sold)}
                icon={<ShoppingCartOutlined />}
                color={c.info}
              />
            </Grid>

            {showProfit && (
              <>
                <Grid item xs={6} md={3}>
                  <StatCard
                    label={t('stats.profit')}
                    value={money(kpi.profit)}
                    unit={store?.currency}
                    icon={<TrendingUpOutlined />}
                    color={c.accent}
                  />
                </Grid>
                <Grid item xs={6} md={3}>
                  <StatCard
                    label={t('stats.marginPercent')}
                    value={percent(kpi.margin_percent)}
                    icon={<TrendingUpOutlined />}
                    color={c.accent}
                  />
                </Grid>
                <Grid item xs={6} md={3}>
                  <StatCard
                    label={t('stats.expenses')}
                    value={money(kpi.expenses_total)}
                    unit={store?.currency}
                    icon={<MoneyOffOutlined />}
                    color={c.warn}
                  />
                </Grid>
                <Grid item xs={6} md={3}>
                  <StatCard
                    label={t('stats.netProfit')}
                    value={money(kpi.net_profit)}
                    unit={store?.currency}
                    icon={<AccountBalanceWalletOutlined />}
                    // Sof natija manfiy bo'lishi mumkin — bu holda
                    // rang ham buni ko'rsatishi kerak.
                    color={Number(kpi.net_profit) >= 0 ? c.accent : c.danger}
                  />
                </Grid>
              </>
            )}
          </Grid>

          {/* Grafik */}
          <Paper sx={{ p: 2.25, borderRadius: '16px', bgcolor: c.surface, mb: 2.5 }}>
            <Typography variant="h4" sx={{ mb: 2 }}>{t('stats.revenue')}</Typography>
            <Box sx={{ height: 280 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={series} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={c.accent} stopOpacity={0.35} />
                      <stop offset="100%" stopColor={c.accent} stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="profitFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={c.info} stopOpacity={0.25} />
                      <stop offset="100%" stopColor={c.info} stopOpacity={0} />
                    </linearGradient>
                  </defs>

                  {/* Faqat gorizontal chiziqlar: vertikal to'r
                      qiymatlarni o'qishga yordam bermaydi, lekin
                      shovqin qo'shadi. */}
                  <CartesianGrid strokeDasharray="3 3" stroke={c.border} vertical={false} />
                  <XAxis dataKey="label" stroke={c.textMuted} fontSize={12} tickLine={false} axisLine={false} />
                  <YAxis
                    stroke={c.textMuted}
                    fontSize={12}
                    tickLine={false}
                    axisLine={false}
                    // Millionlarni to'liq yozish o'qni cho'zib
                    // yuboradi — qisqartiramiz.
                    tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v)}
                  />
                  <ReTooltip {...chartTooltip} />
                  <Area
                    type="monotone"
                    dataKey="revenue"
                    name={t('stats.revenue')}
                    stroke={c.accent}
                    strokeWidth={2}
                    fill="url(#revenueFill)"
                    isAnimationActive={false}
                  />
                  {showProfit && (
                    <Area
                      type="monotone"
                      dataKey="profit"
                      name={t('stats.profit')}
                      stroke={c.info}
                      strokeWidth={2}
                      fill="url(#profitFill)"
                      isAnimationActive={false}
                    />
                  )}
                  <Legend wrapperStyle={{ fontSize: 12, color: c.textMuted }} />
                </AreaChart>
              </ResponsiveContainer>
            </Box>
          </Paper>

          <Grid container spacing={2}>
            {/* To'lov turlari */}
            <Grid item xs={12} md={5}>
              <Paper sx={{ p: 2.25, borderRadius: '16px', bgcolor: c.surface, height: '100%' }}>
                <Typography variant="h4" sx={{ mb: 1 }}>{t('stats.byPayment')}</Typography>
                <Box sx={{ height: 220 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={payments}
                        dataKey="value"
                        nameKey="payment_type"
                        innerRadius={52}
                        outerRadius={82}
                        paddingAngle={3}
                        isAnimationActive={false}
                      >
                        {payments.map((entry, i) => (
                          <Cell key={entry.payment_type} fill={CATEGORY_COLORS[i % CATEGORY_COLORS.length]} />
                        ))}
                      </Pie>
                      <ReTooltip {...chartTooltip} />
                    </PieChart>
                  </ResponsiveContainer>
                </Box>
                <Box sx={{ display: 'grid', gap: 0.75, mt: 1 }}>
                  {payments.map((p, i) => (
                    <Box key={p.payment_type} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Box
                        sx={{
                          width: 10,
                          height: 10,
                          borderRadius: '3px',
                          bgcolor: CATEGORY_COLORS[i % CATEGORY_COLORS.length],
                        }}
                      />
                      <Typography variant="body2" sx={{ flexGrow: 1 }}>
                        {t(`sale.${p.payment_type}`)}
                      </Typography>
                      <Typography variant="body2" className="num" sx={{ fontWeight: 600 }}>
                        {money(p.total)}
                      </Typography>
                      <Typography variant="caption" sx={{ width: 44, textAlign: 'right' }}>
                        {percent(p.percent)}
                      </Typography>
                    </Box>
                  ))}
                </Box>
              </Paper>
            </Grid>

            {/* Kategoriyalar */}
            <Grid item xs={12} md={7}>
              <Paper sx={{ p: 2.25, borderRadius: '16px', bgcolor: c.surface, height: '100%' }}>
                <Typography variant="h4" sx={{ mb: 1.5 }}>{t('stats.byCategory')}</Typography>
                <Box sx={{ display: 'grid', gap: 1.25 }}>
                  {data.categories.slice(0, 8).map((cat, i) => (
                    <Box key={cat.category_name}>
                      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.5 }}>
                        <Typography variant="body2" noWrap sx={{ maxWidth: '60%' }}>
                          {cat.category_name}
                        </Typography>
                        <Typography variant="body2" className="num" sx={{ fontWeight: 600 }}>
                          {money(cat.revenue)}
                        </Typography>
                      </Box>
                      {/* Ustun diagrammasi o'rniga progress-chiziq:
                          u ro'yxat bilan bir qatorda turadi va
                          nomlarni kesib qo'ymaydi. */}
                      <Box sx={{ height: 6, borderRadius: 3, bgcolor: `${c.border}80`, overflow: 'hidden' }}>
                        <Box
                          sx={{
                            height: '100%',
                            width: `${Math.min(100, Number(cat.percent))}%`,
                            bgcolor: CATEGORY_COLORS[i % CATEGORY_COLORS.length],
                          }}
                        />
                      </Box>
                    </Box>
                  ))}
                </Box>
              </Paper>
            </Grid>

            {/* Xodimlar */}
            {data.employees.length > 0 && (
              <Grid item xs={12} md={6}>
                <Paper sx={{ p: 2.25, borderRadius: '16px', bgcolor: c.surface }}>
                  <Typography variant="h4" sx={{ mb: 1.5 }}>{t('stats.byEmployee')}</Typography>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>{t('team.worker')}</TableCell>
                        <TableCell align="right">{t('stats.receipts')}</TableCell>
                        <TableCell align="right">{t('stats.revenue')}</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {data.employees.map((e) => (
                        <TableRow key={e.user_id || e.name}>
                          <TableCell>{e.name}</TableCell>
                          <TableCell align="right" className="num">{e.receipts}</TableCell>
                          <TableCell align="right" className="num" sx={{ fontWeight: 600 }}>
                            {money(e.revenue)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Paper>
              </Grid>
            )}

            {/* Top tovarlar */}
            <Grid item xs={12} md={6}>
              <Paper sx={{ p: 2.25, borderRadius: '16px', bgcolor: c.surface }}>
                <Typography variant="h4" sx={{ mb: 1.5 }}>{t('stats.topProducts')}</Typography>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>{t('product.name')}</TableCell>
                      <TableCell align="right">{t('sale.qty')}</TableCell>
                      <TableCell align="right">{t('stats.revenue')}</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {data.top_products.slice(0, 10).map((p) => (
                      <TableRow key={p.product_id || p.name}>
                        <TableCell sx={{ maxWidth: 200 }}>
                          <Typography variant="body2" noWrap>{p.name}</Typography>
                        </TableCell>
                        <TableCell align="right" className="num">{fmtQty(p.qty)}</TableCell>
                        <TableCell align="right" className="num" sx={{ fontWeight: 600 }}>
                          {money(p.revenue)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Paper>
            </Grid>
          </Grid>
        </>
      )}
    </Box>
  );
}
