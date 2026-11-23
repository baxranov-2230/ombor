/**
 * Yetkazib beruvchilar.
 *
 * Ro'yxat QARZ bo'yicha saralanadi: eng ko'p qarzdor birinchi turadi,
 * chunki bu ekranga asosan "kimga qancha to'lash kerak" degan savol
 * bilan kiriladi.
 */
import { useState } from 'react';
import {
  Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Grid,
  IconButton, Paper, Table, TableBody, TableCell, TableContainer, TableHead,
  TableRow, TextField, Typography, useTheme,
} from '@mui/material';
import { AddRounded, EditOutlined, PaymentsOutlined } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import StatCard from '../components/common/StatCard';
import { errorMessage, supplierApi } from '../api';
import { formatDateTime, money } from '../utils/format';
import useAuthStore from '../store/authStore';

const EMPTY = { name: '', phone: '', address: '', note: '' };

export default function SuppliersPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const store = useAuthStore((s) => s.store);

  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [paying, setPaying] = useState(null);
  const [amount, setAmount] = useState('');

  const { data, isLoading } = useQuery({
    queryKey: ['suppliers', 'page'],
    queryFn: () => supplierApi.list({ size: 200, include_archived: false }),
  });

  const { data: payments } = useQuery({
    queryKey: ['supplier-payments', paying?.id],
    queryFn: () => supplierApi.payments(paying.id),
    enabled: Boolean(paying),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['suppliers'] });
    queryClient.invalidateQueries({ queryKey: ['stock-ins'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard'] });
  };

  const saveMutation = useMutation({
    mutationFn: (payload) =>
      editing?.id ? supplierApi.update(editing.id, payload) : supplierApi.create(payload),
    onSuccess: () => { toast.success(t('common.success')); setEditing(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const payMutation = useMutation({
    mutationFn: () => supplierApi.pay({ supplier_id: paying.id, amount: Number(amount) }),
    onSuccess: () => { toast.success(t('common.success')); setPaying(null); setAmount(''); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const open = (supplier) => {
    setEditing(supplier || {});
    setForm(supplier ? { ...EMPTY, ...supplier } : EMPTY);
  };

  if (isLoading) return <LoadingScreen />;

  const items = data?.items || [];
  const totalDebt = items.reduce((sum, s) => sum + Number(s.debt_total), 0);

  return (
    <Box>
      <PageHeader
        title={t('nav.suppliers')}
        subtitle={`${items.length} ${t('common.rows')}`}
        actions={
          <Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
            {t('common.add')}
          </Button>
        }
      />

      <Grid container spacing={2} sx={{ mb: 2.5 }}>
        <Grid item xs={12} sm={4}>
          <StatCard label={t('dashboard.supplierDebt')} value={money(totalDebt)}
            unit={store?.currency} color={c.violet} />
        </Grid>
      </Grid>

      {items.length === 0 ? (
        <EmptyState title={t('common.empty')} action={
          <Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
            {t('common.add')}
          </Button>
        } />
      ) : (
        <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>{t('common.name')}</TableCell>
                  <TableCell>{t('common.phone')}</TableCell>
                  <TableCell align="right">{t('sale.debt')}</TableCell>
                  <TableCell align="right">{t('common.actions')}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {items.map((s) => (
                  <TableRow key={s.id} hover>
                    <TableCell sx={{ fontWeight: 600 }}>{s.name}</TableCell>
                    <TableCell>{s.phone || '—'}</TableCell>
                    <TableCell align="right" className="num"
                      sx={{ fontWeight: 700, color: Number(s.debt_total) > 0 ? c.warn : 'inherit' }}>
                      {Number(s.debt_total) > 0 ? money(s.debt_total) : '—'}
                    </TableCell>
                    <TableCell align="right">
                      {Number(s.debt_total) > 0 && (
                        <Button size="small" variant="outlined" startIcon={<PaymentsOutlined />}
                          onClick={() => { setPaying(s); setAmount(String(s.debt_total)); }}
                          sx={{ mr: 1 }}>
                          {t('common.amount')}
                        </Button>
                      )}
                      <IconButton size="small" onClick={() => open(s)}>
                        <EditOutlined fontSize="small" />
                      </IconButton>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>
      )}

      <Dialog open={editing !== null} onClose={() => setEditing(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{editing?.id ? t('common.edit') : t('common.add')}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gap: 2, pt: 0.5 }}>
            <TextField label={t('common.name')} value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} autoFocus fullWidth />
            <TextField label={t('common.phone')} value={form.phone || ''}
              onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))} type="tel" fullWidth />
            <TextField label={t('common.address')} value={form.address || ''}
              onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))} fullWidth />
            <TextField label={t('common.note')} value={form.note || ''}
              onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))} multiline rows={2} fullWidth />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setEditing(null)} color="inherit">{t('common.cancel')}</Button>
          <Button variant="contained" disabled={!form.name?.trim() || saveMutation.isPending}
            onClick={() => saveMutation.mutate({
              name: form.name.trim(),
              phone: form.phone?.trim() || null,
              address: form.address?.trim() || null,
              note: form.note?.trim() || null,
            })}>
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={Boolean(paying)} onClose={() => setPaying(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{paying?.name}</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {t('sale.debt')}: {money(paying?.debt_total)}
          </Typography>
          <TextField value={amount} onChange={(e) => setAmount(e.target.value.replace(/[^\d.]/g, ''))}
            label={t('common.amount')} fullWidth autoFocus
            inputProps={{ inputMode: 'numeric', style: { fontSize: 20, fontWeight: 700, textAlign: 'right' } }} />

          {(payments || []).length > 0 && (
            <Box sx={{ mt: 2.5 }}>
              <Typography variant="caption" sx={{ display: 'block', mb: 1 }}>
                Oxirgi to'lovlar
              </Typography>
              {payments.slice(0, 5).map((p) => (
                <Box key={p.id} sx={{ display: 'flex', justifyContent: 'space-between', py: 0.5 }}>
                  <Typography variant="caption">{formatDateTime(p.created_at)}</Typography>
                  <Typography variant="caption" className="num" sx={{ fontWeight: 600 }}>
                    {money(p.amount)}
                  </Typography>
                </Box>
              ))}
            </Box>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setPaying(null)} color="inherit">{t('common.cancel')}</Button>
          <Button variant="contained" disabled={!Number(amount) || payMutation.isPending}
            onClick={() => payMutation.mutate()}>
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
