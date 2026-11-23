/**
 * Qarzlar.
 *
 * Ikki daraja: mijozlar ro'yxati va tanlangan mijozning cheklari.
 * Muddati o'tgan qarz alohida rang bilan ajratiladi — do'kon egasi
 * kimga qo'ng'iroq qilishni shu ro'yxatdan aniqlaydi.
 */
import { useState } from 'react';
import {
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Grid,
  Paper,
  TextField,
  Typography,
  useTheme,
} from '@mui/material';
import { AddRounded, PaymentsOutlined } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import CustomerPicker from '../components/sale/CustomerPicker';
import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import StatCard from '../components/common/StatCard';
import { debtApi, errorMessage } from '../api';
import { formatDate, formatDateTime, money } from '../utils/format';
import useAuthStore from '../store/authStore';

export default function DebtsPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const store = useAuthStore((s) => s.store);

  const [selected, setSelected] = useState(null);
  const [paying, setPaying] = useState(null);
  const [amount, setAmount] = useState('');
  const [manualOpen, setManualOpen] = useState(false);
  const [manual, setManual] = useState({ customerId: null, customerName: '', amount: '', note: '' });
  const [pickerOpen, setPickerOpen] = useState(false);

  const { data: summary = [], isLoading } = useQuery({
    queryKey: ['debts', 'summary'],
    queryFn: () => debtApi.summary(),
  });

  const { data: sales } = useQuery({
    queryKey: ['debts', 'sales', selected?.customer_id],
    queryFn: () => debtApi.sales({ customer_id: selected.customer_id, size: 100 }),
    enabled: Boolean(selected),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['debts'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard'] });
  };

  const payMutation = useMutation({
    mutationFn: () => debtApi.pay({ sale_id: paying.id, amount: Number(amount) }),
    onSuccess: () => {
      toast.success(t('common.success'));
      setPaying(null); setAmount(''); invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const manualMutation = useMutation({
    mutationFn: () =>
      debtApi.manual({
        customer_id: manual.customerId,
        amount: Number(manual.amount),
        note: manual.note.trim() || null,
      }),
    onSuccess: () => {
      toast.success(t('common.success'));
      setManualOpen(false);
      setManual({ customerId: null, customerName: '', amount: '', note: '' });
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  if (isLoading) return <LoadingScreen />;

  const total = summary.reduce((sum, r) => sum + Number(r.debt_total), 0);
  const overdue = summary.reduce((sum, r) => sum + Number(r.overdue_total), 0);

  return (
    <Box>
      <PageHeader
        title={t('nav.debts')}
        subtitle={`${summary.length} ${t('nav.customers').toLowerCase()}`}
        actions={
          <Button variant="contained" startIcon={<AddRounded />} onClick={() => setManualOpen(true)}>
            {t('common.add')}
          </Button>
        }
      />

      <Grid container spacing={2} sx={{ mb: 2.5 }}>
        <Grid item xs={6} md={3}>
          <StatCard label={t('dashboard.customerDebt')} value={money(total)} unit={store?.currency} color={c.warn} />
        </Grid>
        <Grid item xs={6} md={3}>
          <StatCard label="Muddati o'tgan" value={money(overdue)} unit={store?.currency} color={c.danger} />
        </Grid>
      </Grid>

      {summary.length === 0 ? (
        <EmptyState title={t('common.empty')} hint={t('sale.payDebt')} />
      ) : (
        <Grid container spacing={2}>
          {/* Mijozlar */}
          <Grid item xs={12} md={5}>
            <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
              {summary.map((row) => {
                const active = selected?.customer_id === row.customer_id;
                const hasOverdue = Number(row.overdue_total) > 0;
                return (
                  <Box
                    key={row.customer_id}
                    onClick={() => setSelected(row)}
                    sx={{
                      p: 1.75,
                      cursor: 'pointer',
                      borderBottom: `1px solid ${c.border}`,
                      bgcolor: active ? `${c.accent}12` : 'transparent',
                      borderLeft: `3px solid ${hasOverdue ? c.danger : 'transparent'}`,
                      '&:hover': { bgcolor: `${c.border}66` },
                    }}
                  >
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                        <Typography sx={{ fontWeight: 600 }} noWrap>{row.customer_name}</Typography>
                        <Typography variant="caption">
                          {row.customer_phone || '—'} · {row.sale_count} ta chek
                        </Typography>
                      </Box>
                      <Box sx={{ textAlign: 'right' }}>
                        <Typography className="num" sx={{ fontWeight: 700, color: c.warn }}>
                          {money(row.debt_total)}
                        </Typography>
                        {hasOverdue && (
                          <Chip size="small" label={money(row.overdue_total)}
                            sx={{ height: 18, fontSize: '0.65rem', bgcolor: `${c.danger}22`, color: c.danger }} />
                        )}
                      </Box>
                    </Box>
                  </Box>
                );
              })}
            </Paper>
          </Grid>

          {/* Cheklar */}
          <Grid item xs={12} md={7}>
            {selected ? (
              <Paper sx={{ p: 2, borderRadius: '16px', bgcolor: c.surface }}>
                <Typography variant="h4" sx={{ mb: 1.5 }}>{selected.customer_name}</Typography>
                <Box sx={{ display: 'grid', gap: 1 }}>
                  {(sales?.items || []).map((sale) => (
                    <Box
                      key={sale.id}
                      sx={{
                        p: 1.5, borderRadius: '12px', bgcolor: c.surfaceAlt,
                        display: 'flex', alignItems: 'center', gap: 1,
                      }}
                    >
                      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                        <Typography sx={{ fontWeight: 600 }}>№{sale.receipt_no}</Typography>
                        <Typography variant="caption">{formatDateTime(sale.created_at)}</Typography>
                      </Box>
                      <Typography className="num" sx={{ fontWeight: 700, color: c.warn }}>
                        {money(sale.debt_remaining)}
                      </Typography>
                      <Button
                        size="small" variant="outlined" startIcon={<PaymentsOutlined />}
                        onClick={() => { setPaying(sale); setAmount(String(sale.debt_remaining)); }}
                      >
                        {t('common.amount')}
                      </Button>
                    </Box>
                  ))}
                </Box>
              </Paper>
            ) : (
              <EmptyState title={t('sale.selectCustomer')} />
            )}
          </Grid>
        </Grid>
      )}

      {/* To'lov */}
      <Dialog open={Boolean(paying)} onClose={() => setPaying(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>№{paying?.receipt_no} · {t('common.amount')}</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {t('sale.debt')}: {money(paying?.debt_remaining)}
          </Typography>
          <TextField
            value={amount} onChange={(e) => setAmount(e.target.value.replace(/[^\d.]/g, ''))}
            label={t('common.amount')} fullWidth autoFocus
            inputProps={{ inputMode: 'numeric', style: { fontSize: 20, fontWeight: 700, textAlign: 'right' } }}
          />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setPaying(null)} color="inherit">{t('common.cancel')}</Button>
          <Button variant="contained" disabled={!Number(amount) || payMutation.isPending}
            onClick={() => payMutation.mutate()}>
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Qo'lda qarz */}
      <Dialog open={manualOpen} onClose={() => setManualOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('common.add')}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gap: 2, pt: 0.5 }}>
            <Button variant="outlined" onClick={() => setPickerOpen(true)} sx={{ justifyContent: 'flex-start' }}>
              {manual.customerName || t('sale.selectCustomer')}
            </Button>
            <TextField
              label={t('common.amount')} value={manual.amount}
              onChange={(e) => setManual((m) => ({ ...m, amount: e.target.value.replace(/[^\d.]/g, '') }))}
              fullWidth inputProps={{ inputMode: 'numeric' }}
            />
            <TextField
              label={t('common.note')} value={manual.note}
              onChange={(e) => setManual((m) => ({ ...m, note: e.target.value }))}
              fullWidth multiline rows={2}
            />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setManualOpen(false)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained"
            disabled={!manual.customerId || !Number(manual.amount) || manualMutation.isPending}
            onClick={() => manualMutation.mutate()}
          >
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <CustomerPicker
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        onPick={(customer) => {
          setManual((m) => ({ ...m, customerId: customer?.id || null, customerName: customer?.name || '' }));
          setPickerOpen(false);
        }}
      />
    </Box>
  );
}
