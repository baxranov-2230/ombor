/**
 * Tovar kirimi.
 *
 * Hujjat tuzilganda uchta narsa bir vaqtda o'zgaradi: qoldiq oshadi,
 * tannarx o'rtacha tortilgan qiymat bo'yicha qayta hisoblanadi, va
 * to'lanmagan qism yetkazib beruvchiga qarz bo'lib yoziladi. Buni
 * server bajaradi — bu yerda faqat hujjat yig'iladi.
 */
import { useState } from 'react';
import {
  Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  MenuItem, Paper, Table, TableBody, TableCell, TableContainer, TableHead,
  TablePagination, TableRow, TextField, Typography, useTheme,
} from '@mui/material';
import { AddRounded } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import ProductLinesEditor from '../components/docs/ProductLinesEditor';
import { errorMessage, stockInApi, supplierApi } from '../api';
import { formatDateTime, money } from '../utils/format';
import useAuthStore from '../store/authStore';

export default function StockInPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const store = useAuthStore((s) => s.store);

  const [page, setPage] = useState(0);
  const [creating, setCreating] = useState(false);
  const [lines, setLines] = useState([]);
  const [head, setHead] = useState({ supplier_id: '', invoice_no: '', paid_amount: '', note: '' });
  const [detail, setDetail] = useState(null);
  const [canceling, setCanceling] = useState(null);

  const { data, isLoading } = useQuery({
    queryKey: ['stock-ins', page],
    queryFn: () => stockInApi.list({ page: page + 1, size: 50, include_canceled: true }),
  });

  const { data: suppliers } = useQuery({
    queryKey: ['suppliers', 'list'],
    queryFn: () => supplierApi.list({ size: 200 }),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['stock-ins'] });
    queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
    queryClient.invalidateQueries({ queryKey: ['products'] });
    queryClient.invalidateQueries({ queryKey: ['suppliers'] });
  };

  const createMutation = useMutation({
    mutationFn: (payload) => stockInApi.create(payload),
    onSuccess: () => {
      toast.success(t('common.success'));
      setCreating(false); setLines([]);
      setHead({ supplier_id: '', invoice_no: '', paid_amount: '', note: '' });
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => stockInApi.cancel(id, {}),
    onSuccess: () => { toast.success(t('common.success')); setCanceling(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const total = lines.reduce((sum, l) => sum + Number(l.qty || 0) * Number(l.cost_price || 0), 0);
  const items = data?.items || [];

  return (
    <Box>
      <PageHeader
        title={t('nav.stockin')}
        subtitle={data ? `${data.total} ${t('common.rows')}` : undefined}
        actions={
          <Button variant="contained" startIcon={<AddRounded />} onClick={() => setCreating(true)}>
            {t('common.add')}
          </Button>
        }
      />

      <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>№</TableCell>
                <TableCell>{t('common.date')}</TableCell>
                <TableCell>{t('nav.suppliers')}</TableCell>
                <TableCell align="center">{t('sale.qty')}</TableCell>
                <TableCell align="right">{t('common.total')}</TableCell>
                <TableCell align="right">{t('sale.debt')}</TableCell>
                <TableCell align="right">{t('common.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {items.map((doc) => (
                <TableRow
                  key={doc.id} hover
                  onClick={() => stockInApi.get(doc.id).then(setDetail)}
                  sx={{ cursor: 'pointer', opacity: doc.is_canceled ? 0.45 : 1 }}
                >
                  <TableCell className="num" sx={{ fontWeight: 700 }}>№{doc.doc_no}</TableCell>
                  <TableCell>{formatDateTime(doc.created_at)}</TableCell>
                  <TableCell>{doc.supplier_name || '—'}</TableCell>
                  <TableCell align="center">{doc.item_count}</TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 700 }}>{money(doc.total)}</TableCell>
                  <TableCell align="right" className="num">
                    {Number(doc.debt_remaining) > 0 ? (
                      <Chip size="small" label={money(doc.debt_remaining)}
                        sx={{ bgcolor: `${c.warn}1F`, color: c.warn }} />
                    ) : '—'}
                  </TableCell>
                  <TableCell align="right">
                    {!doc.is_canceled && (
                      <Button size="small" color="error"
                        onClick={(e) => { e.stopPropagation(); setCanceling(doc); }}>
                        {t('common.cancel')}
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>

        {items.length === 0 && !isLoading && <EmptyState title={t('common.empty')} />}

        <TablePagination component="div" count={data?.total || 0} page={page}
          onPageChange={(_, p) => setPage(p)} rowsPerPage={50} rowsPerPageOptions={[50]}
          sx={{ borderTop: `1px solid ${c.border}` }} />
      </Paper>

      {/* Yangi kirim */}
      <Dialog open={creating} onClose={() => setCreating(false)} maxWidth="md" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('nav.stockin')}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2, mb: 2, pt: 0.5 }}>
            <TextField select label={t('nav.suppliers')} value={head.supplier_id}
              onChange={(e) => setHead((h) => ({ ...h, supplier_id: e.target.value }))} fullWidth>
              <MenuItem value="">—</MenuItem>
              {(suppliers?.items || []).map((s) => <MenuItem key={s.id} value={s.id}>{s.name}</MenuItem>)}
            </TextField>
            <TextField label="Nakladnoy №" value={head.invoice_no}
              onChange={(e) => setHead((h) => ({ ...h, invoice_no: e.target.value }))} fullWidth />
          </Box>

          <ProductLinesEditor
            lines={lines} onChange={setLines}
            columns={[{ key: 'cost_price', label: t('product.costPrice'), defaultFrom: 'cost_price' }]}
          />

          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2, mt: 2 }}>
            <TextField
              label="To'langan summa" value={head.paid_amount}
              onChange={(e) => setHead((h) => ({ ...h, paid_amount: e.target.value.replace(/[^\d.]/g, '') }))}
              fullWidth inputProps={{ inputMode: 'numeric' }}
              helperText={`Qarz: ${money(Math.max(0, total - Number(head.paid_amount || 0)))}`}
            />
            <TextField label={t('common.note')} value={head.note}
              onChange={(e) => setHead((h) => ({ ...h, note: e.target.value }))} fullWidth />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setCreating(false)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained" disabled={lines.length === 0 || createMutation.isPending}
            onClick={() => createMutation.mutate({
              supplier_id: head.supplier_id || null,
              invoice_no: head.invoice_no.trim() || null,
              paid_amount: Number(head.paid_amount) || 0,
              note: head.note.trim() || null,
              items: lines.map((l) => ({
                product_id: l.product_id,
                qty: Number(l.qty),
                cost_price: Number(l.cost_price) || 0,
              })),
            })}
          >
            {t('common.save')} · {money(total)}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Tafsilot */}
      <Dialog open={Boolean(detail)} onClose={() => setDetail(null)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>
          №{detail?.doc_no} · {detail?.supplier_name || '—'}
        </DialogTitle>
        <DialogContent>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('product.name')}</TableCell>
                <TableCell align="right">{t('sale.qty')}</TableCell>
                <TableCell align="right">{t('product.costPrice')}</TableCell>
                <TableCell align="right">{t('common.total')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {(detail?.items || []).map((item) => (
                <TableRow key={item.id}>
                  <TableCell>{item.product_name}</TableCell>
                  <TableCell align="right" className="num">{item.qty}</TableCell>
                  <TableCell align="right" className="num">{money(item.cost_price)}</TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 600 }}>{money(item.total)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <Box sx={{ mt: 2, display: 'grid', gap: 0.5 }}>
            <Row label={t('common.total')} value={money(detail?.total)} />
            <Row label="To'langan" value={money(detail?.paid_amount)} />
            <Row label={t('sale.debt')} value={money(detail?.debt_remaining)} tone={c.warn} />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5 }}>
          <Button onClick={() => setDetail(null)}>{t('common.close')}</Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(canceling)} title={t('common.cancel')}
        text={`№${canceling?.doc_no} bekor qilinsinmi? Qoldiqlar qaytariladi.`}
        danger loading={cancelMutation.isPending}
        onConfirm={() => cancelMutation.mutate(canceling.id)}
        onClose={() => setCanceling(null)}
      />
    </Box>
  );
}

function Row({ label, value, tone }) {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
      <Typography variant="body2" color="text.secondary">{label}</Typography>
      <Typography variant="body2" className="num" sx={{ fontWeight: 600, color: tone }}>{value}</Typography>
    </Box>
  );
}
