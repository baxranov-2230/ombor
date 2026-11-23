/** Xarajatlar va ularning turkumlari. */
import { useState } from 'react';
import {
  Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Grid,
  IconButton, MenuItem, Paper, Table, TableBody, TableCell, TableContainer,
  TableHead, TablePagination, TableRow, TextField, Typography, useTheme,
} from '@mui/material';
import { AddRounded, DeleteOutlineRounded, EditOutlined } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import StatCard from '../components/common/StatCard';
import { errorMessage, expenseApi } from '../api';
import { formatDate, isoDate, money } from '../utils/format';
import { colorForName } from '../theme';
import useAuthStore from '../store/authStore';

export default function ExpensesPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const store = useAuthStore((s) => s.store);

  const monthStart = isoDate(new Date(new Date().getFullYear(), new Date().getMonth(), 1));
  const [dateFrom, setDateFrom] = useState(monthStart);
  const [dateTo, setDateTo] = useState(isoDate(new Date()));
  const [page, setPage] = useState(0);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ title: '', amount: '', category_id: '', spent_on: isoDate(new Date()), note: '' });
  const [deleting, setDeleting] = useState(null);
  const [catOpen, setCatOpen] = useState(false);
  const [catName, setCatName] = useState('');

  const { data, isLoading } = useQuery({
    queryKey: ['expenses', dateFrom, dateTo, page],
    queryFn: () => expenseApi.list({ date_from: dateFrom, date_to: dateTo, page: page + 1, size: 50 }),
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['expense-categories'],
    queryFn: expenseApi.categories,
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['expenses'] });
    queryClient.invalidateQueries({ queryKey: ['expense-categories'] });
  };

  const saveMutation = useMutation({
    mutationFn: (payload) => (editing?.id ? expenseApi.update(editing.id, payload) : expenseApi.create(payload)),
    onSuccess: () => { toast.success(t('common.success')); setEditing(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => expenseApi.remove(id),
    onSuccess: (res) => { toast.success(res.detail); setDeleting(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const catMutation = useMutation({
    mutationFn: () => expenseApi.createCategory({ name: catName.trim() }),
    onSuccess: () => { setCatOpen(false); setCatName(''); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const open = (expense) => {
    setEditing(expense || {});
    setForm(expense
      ? { ...expense, category_id: expense.category_id || '', amount: String(expense.amount) }
      : { title: '', amount: '', category_id: '', spent_on: isoDate(new Date()), note: '' });
  };

  const items = data?.items || [];
  const total = items.reduce((sum, x) => sum + Number(x.amount), 0);

  return (
    <Box>
      <PageHeader
        title={t('nav.expenses')}
        subtitle={data ? `${data.total} ${t('common.rows')}` : undefined}
        actions={
          <>
            <TextField type="date" size="small" label={t('common.from')} value={dateFrom}
              onChange={(e) => { setDateFrom(e.target.value); setPage(0); }} InputLabelProps={{ shrink: true }} />
            <TextField type="date" size="small" label={t('common.to')} value={dateTo}
              onChange={(e) => { setDateTo(e.target.value); setPage(0); }} InputLabelProps={{ shrink: true }} />
            <Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
              {t('common.add')}
            </Button>
          </>
        }
      />

      <Grid container spacing={2} sx={{ mb: 2.5 }}>
        <Grid item xs={12} sm={4}>
          <StatCard label={t('stats.expenses')} value={money(total)} unit={store?.currency} color={c.warn} />
        </Grid>
        {categories.slice(0, 3).map((cat) => (
          <Grid item xs={6} sm={2.66} key={cat.id}>
            <StatCard compact label={cat.name} value={money(cat.month_total)} color={cat.color || colorForName(cat.name)} />
          </Grid>
        ))}
      </Grid>

      <Box sx={{ display: 'flex', gap: 0.75, mb: 2, flexWrap: 'wrap', alignItems: 'center' }}>
        {categories.map((cat) => (
          <Chip key={cat.id} label={cat.name} size="small"
            sx={{ bgcolor: `${cat.color || colorForName(cat.name)}1F`, color: cat.color || colorForName(cat.name) }} />
        ))}
        <Button size="small" startIcon={<AddRounded />} onClick={() => setCatOpen(true)}>
          {t('nav.categories')}
        </Button>
      </Box>

      <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('common.date')}</TableCell>
                <TableCell>{t('common.name')}</TableCell>
                <TableCell>{t('product.category')}</TableCell>
                <TableCell>{t('sale.soldBy')}</TableCell>
                <TableCell align="right">{t('common.amount')}</TableCell>
                <TableCell align="right">{t('common.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {items.map((x) => (
                <TableRow key={x.id} hover>
                  <TableCell>{formatDate(x.spent_on)}</TableCell>
                  <TableCell sx={{ fontWeight: 600 }}>{x.title}</TableCell>
                  <TableCell>{x.category_name || '—'}</TableCell>
                  <TableCell>
                    <Typography variant="body2" color="text.secondary">{x.created_by_name || '—'}</Typography>
                  </TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 700, color: c.warn }}>
                    {money(x.amount)}
                  </TableCell>
                  <TableCell align="right">
                    <IconButton size="small" onClick={() => open(x)}><EditOutlined fontSize="small" /></IconButton>
                    <IconButton size="small" onClick={() => setDeleting(x)} sx={{ color: c.danger }}>
                      <DeleteOutlineRounded fontSize="small" />
                    </IconButton>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>

        {items.length === 0 && !isLoading && <EmptyState title={t('common.empty')} />}

        <TablePagination
          component="div" count={data?.total || 0} page={page}
          onPageChange={(_, p) => setPage(p)} rowsPerPage={50}
          rowsPerPageOptions={[50]} sx={{ borderTop: `1px solid ${c.border}` }}
        />
      </Paper>

      <Dialog open={editing !== null} onClose={() => setEditing(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{editing?.id ? t('common.edit') : t('common.add')}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gap: 2, pt: 0.5 }}>
            <TextField label={t('common.name')} value={form.title} onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))} autoFocus fullWidth />
            <TextField label={t('common.amount')} value={form.amount}
              onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value.replace(/[^\d.]/g, '') }))}
              fullWidth inputProps={{ inputMode: 'numeric' }} />
            <TextField select label={t('product.category')} value={form.category_id}
              onChange={(e) => setForm((f) => ({ ...f, category_id: e.target.value }))} fullWidth>
              <MenuItem value="">—</MenuItem>
              {categories.map((cat) => <MenuItem key={cat.id} value={cat.id}>{cat.name}</MenuItem>)}
            </TextField>
            <TextField type="date" label={t('common.date')} value={form.spent_on}
              onChange={(e) => setForm((f) => ({ ...f, spent_on: e.target.value }))}
              InputLabelProps={{ shrink: true }} fullWidth />
            <TextField label={t('common.note')} value={form.note || ''}
              onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))} multiline rows={2} fullWidth />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setEditing(null)} color="inherit">{t('common.cancel')}</Button>
          <Button variant="contained" disabled={!form.title.trim() || !Number(form.amount) || saveMutation.isPending}
            onClick={() => saveMutation.mutate({
              title: form.title.trim(),
              amount: Number(form.amount),
              category_id: form.category_id || null,
              spent_on: form.spent_on,
              note: form.note?.trim() || null,
            })}>
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={catOpen} onClose={() => setCatOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('nav.categories')}</DialogTitle>
        <DialogContent>
          <TextField label={t('common.name')} value={catName} onChange={(e) => setCatName(e.target.value)}
            fullWidth autoFocus sx={{ mt: 0.5 }} />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setCatOpen(false)} color="inherit">{t('common.cancel')}</Button>
          <Button variant="contained" disabled={!catName.trim()} onClick={() => catMutation.mutate()}>
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deleting)} title={t('common.delete')}
        text={t('common.deleteConfirm', { name: deleting?.title })}
        danger loading={deleteMutation.isPending}
        onConfirm={() => deleteMutation.mutate(deleting.id)}
        onClose={() => setDeleting(null)}
      />
    </Box>
  );
}
