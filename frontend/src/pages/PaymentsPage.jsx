/**
 * Asosiy admin: to'lovlar tarixi.
 *
 * Har bir yozuv — admin belgilagan to'lov: qaysi do'kon, necha oyga,
 * qancha, qaysi davr uchun. Xato belgilangan to'lov bekor qilinadi —
 * do'kon muddati qolgan to'lovlardan qayta hisoblanadi.
 */
import { useMemo, useState } from 'react';
import {
  Box, Chip, IconButton, InputAdornment, Paper, Table, TableBody, TableCell,
  TableContainer, TableHead, TableRow, TextField, Tooltip, Typography, useTheme,
} from '@mui/material';
import {
  PaymentsOutlined, ReceiptLongOutlined, SearchRounded, TrendingUpRounded, UndoRounded,
} from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import StatCard from '../components/common/StatCard';
import { adminApi, errorMessage } from '../api';
import { formatDate, formatDateTime, money } from '../utils/format';

export default function PaymentsPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [search, setSearch] = useState('');
  const [canceling, setCanceling] = useState(null);

  const { data: payments = [], isLoading } = useQuery({
    queryKey: ['admin-payments', 'all'],
    queryFn: () => adminApi.payments({ limit: 1000 }),
  });
  const { data: summary } = useQuery({
    queryKey: ['admin-summary'],
    queryFn: adminApi.summary,
  });

  const cancelMutation = useMutation({
    mutationFn: adminApi.cancelPayment,
    onSuccess: () => {
      toast.success(t('payments.canceled'));
      setCanceling(null);
      queryClient.invalidateQueries({ queryKey: ['admin-payments'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stores'] });
      queryClient.invalidateQueries({ queryKey: ['admin-summary'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return payments;
    return payments.filter((p) =>
      [p.store_name, p.payment_ref].filter(Boolean).some((v) => v.toLowerCase().includes(q)),
    );
  }, [payments, search]);

  if (isLoading) return <LoadingScreen />;

  const paidCount = payments.filter((p) => p.status === 'paid').length;

  return (
    <Box>
      <PageHeader title={t('nav.payments')} subtitle={t('payments.subtitle', { count: paidCount })} />

      {summary && (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(3, 1fr)' }, gap: 1.5, mb: 2.5 }}>
          <StatCard compact label={t('stores.stat.revenueMonth')} value={money(summary.revenue_month)}
            icon={<TrendingUpRounded />} color={c.accent} />
          <StatCard compact label={t('payments.revenueTotal')} value={money(summary.revenue_total)}
            icon={<PaymentsOutlined />} color={c.info} />
          <StatCard compact label={t('payments.count')} value={paidCount}
            icon={<ReceiptLongOutlined />} color={c.warn} />
        </Box>
      )}

      <TextField
        size="small"
        placeholder={t('payments.search')}
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        sx={{ minWidth: 260, mb: 2 }}
        InputProps={{
          startAdornment: (
            <InputAdornment position="start"><SearchRounded fontSize="small" /></InputAdornment>
          ),
        }}
      />

      {payments.length === 0 ? (
        <EmptyState title={t('payments.empty')} hint={t('payments.emptyHint')} />
      ) : (
        <TableContainer component={Paper} sx={{ borderRadius: '14px', bgcolor: c.surface }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('payments.date')}</TableCell>
                <TableCell>{t('payments.store')}</TableCell>
                <TableCell>{t('payments.period')}</TableCell>
                <TableCell align="right">{t('stores.amount')}</TableCell>
                <TableCell>{t('stores.paymentRef')}</TableCell>
                <TableCell>{t('payments.statusLabel')}</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {visible.map((p) => (
                <TableRow key={p.id} sx={{ opacity: p.status === 'canceled' ? 0.5 : 1 }}>
                  <TableCell sx={{ whiteSpace: 'nowrap' }}>{formatDateTime(p.paid_at || p.created_at)}</TableCell>
                  <TableCell sx={{ fontWeight: 600 }}>{p.store_name}</TableCell>
                  <TableCell sx={{ whiteSpace: 'nowrap' }}>
                    {t('stores.monthsCount', { count: p.months })}
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      {formatDate(p.starts_at)} — {formatDate(p.ends_at)}
                    </Typography>
                  </TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 700, whiteSpace: 'nowrap' }}>
                    {money(p.amount)}
                  </TableCell>
                  <TableCell>{p.payment_ref || '—'}</TableCell>
                  <TableCell>
                    <Chip
                      size="small"
                      label={t(`payments.status.${p.status}`)}
                      sx={{
                        bgcolor: p.status === 'paid' ? `${c.accent}1F` : `${c.danger}1F`,
                        color: p.status === 'paid' ? c.accent : c.danger,
                      }}
                    />
                  </TableCell>
                  <TableCell align="right">
                    {p.status === 'paid' && (
                      <Tooltip title={t('payments.cancel')}>
                        <IconButton size="small" sx={{ color: c.danger }} onClick={() => setCanceling(p)}>
                          <UndoRounded fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}

      <ConfirmDialog
        open={Boolean(canceling)}
        title={t('payments.cancel')}
        text={t('payments.cancelConfirm', {
          store: canceling?.store_name,
          amount: canceling ? money(canceling.amount) : '',
        })}
        danger
        loading={cancelMutation.isPending}
        onConfirm={() => cancelMutation.mutate(canceling.id)}
        onClose={() => setCanceling(null)}
      />
    </Box>
  );
}
