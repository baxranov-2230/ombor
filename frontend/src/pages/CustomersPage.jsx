/** Mijozlar ro'yxati va kartochkasi. */
import { useState } from 'react';
import {
  Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, IconButton,
  InputAdornment, Paper, Table, TableBody, TableCell, TableContainer, TableHead,
  TablePagination, TableRow, TextField, Typography, useTheme,
} from '@mui/material';
import { AddRounded, DeleteOutlineRounded, EditOutlined, SearchRounded } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import { customerApi, errorMessage } from '../api';
import { money } from '../utils/format';
import useDebounce from '../utils/useDebounce';

const EMPTY = { name: '', phone: '', address: '', note: '', credit_limit: '' };

export default function CustomersPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(25);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [deleting, setDeleting] = useState(null);

  const debounced = useDebounce(search, 350);

  const { data, isLoading } = useQuery({
    queryKey: ['customers', 'page', debounced, page, size],
    queryFn: () => customerApi.list({ q: debounced || undefined, page: page + 1, size, only_active: false }),
  });

  const saveMutation = useMutation({
    mutationFn: (payload) =>
      editing?.id ? customerApi.update(editing.id, payload) : customerApi.create(payload),
    onSuccess: () => {
      toast.success(t('common.success'));
      setEditing(null);
      queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => customerApi.remove(id),
    onSuccess: (res) => {
      toast.success(res.detail);
      setDeleting(null);
      queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const open = (customer) => {
    setEditing(customer || {});
    setForm(customer ? { ...EMPTY, ...customer, credit_limit: Number(customer.credit_limit) || '' } : EMPTY);
  };

  const items = data?.items || [];

  return (
    <Box>
      <PageHeader
        title={t('nav.customers')}
        subtitle={data ? `${data.total} ${t('common.rows')}` : undefined}
        actions={
          <Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
            {t('common.add')}
          </Button>
        }
      />

      <TextField
        value={search} onChange={(e) => { setSearch(e.target.value); setPage(0); }}
        placeholder={t('common.search')} size="small"
        sx={{ mb: 2, maxWidth: 380, width: '100%' }}
        InputProps={{ startAdornment: <InputAdornment position="start"><SearchRounded fontSize="small" /></InputAdornment> }}
      />

      <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('common.name')}</TableCell>
                <TableCell>{t('common.phone')}</TableCell>
                <TableCell>{t('common.address')}</TableCell>
                <TableCell align="right">{t('sale.debt')}</TableCell>
                <TableCell align="right">{t('common.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {items.map((customer) => (
                <TableRow key={customer.id} hover sx={{ opacity: customer.is_active ? 1 : 0.5 }}>
                  <TableCell sx={{ fontWeight: 600 }}>{customer.name}</TableCell>
                  <TableCell>{customer.phone || '—'}</TableCell>
                  <TableCell>
                    <Typography variant="body2" color="text.secondary" noWrap sx={{ maxWidth: 220 }}>
                      {customer.address || '—'}
                    </Typography>
                  </TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 700, color: Number(customer.debt_total) > 0 ? c.warn : 'inherit' }}>
                    {Number(customer.debt_total) > 0 ? money(customer.debt_total) : '—'}
                  </TableCell>
                  <TableCell align="right">
                    <IconButton size="small" onClick={() => open(customer)}><EditOutlined fontSize="small" /></IconButton>
                    <IconButton size="small" onClick={() => setDeleting(customer)} sx={{ color: c.danger }}>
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
          onPageChange={(_, p) => setPage(p)} rowsPerPage={size}
          onRowsPerPageChange={(e) => { setSize(Number(e.target.value)); setPage(0); }}
          rowsPerPageOptions={[25, 50, 100]}
          sx={{ borderTop: `1px solid ${c.border}` }}
        />
      </Paper>

      <Dialog open={editing !== null} onClose={() => setEditing(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{editing?.id ? t('common.edit') : t('common.add')}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gap: 2, pt: 0.5 }}>
            <TextField label={t('common.name')} value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} autoFocus fullWidth />
            <TextField label={t('common.phone')} value={form.phone || ''} onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))} type="tel" fullWidth />
            <TextField label={t('common.address')} value={form.address || ''} onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))} fullWidth />
            <TextField
              label="Nasiya chegarasi" value={form.credit_limit}
              onChange={(e) => setForm((f) => ({ ...f, credit_limit: e.target.value.replace(/[^\d.]/g, '') }))}
              fullWidth helperText="0 — cheklanmagan"
            />
            <TextField label={t('common.note')} value={form.note || ''} onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))} multiline rows={2} fullWidth />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setEditing(null)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained" disabled={!form.name?.trim() || saveMutation.isPending}
            onClick={() => saveMutation.mutate({
              name: form.name.trim(),
              phone: form.phone?.trim() || null,
              address: form.address?.trim() || null,
              note: form.note?.trim() || null,
              credit_limit: Number(form.credit_limit) || 0,
            })}
          >
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deleting)} title={t('common.delete')}
        text={t('common.deleteConfirm', { name: deleting?.name })}
        danger loading={deleteMutation.isPending}
        onConfirm={() => deleteMutation.mutate(deleting.id)}
        onClose={() => setDeleting(null)}
      />
    </Box>
  );
}
