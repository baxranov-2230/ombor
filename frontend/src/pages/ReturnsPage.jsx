/**
 * Qaytarishlar.
 *
 * Chek raqami bo'yicha izlash — asosiy yo'l: shunda narx sotilgan
 * narxda olinadi va bir tovarni ikki marta qaytarib olishning oldi
 * olinadi. Har bir satrda "qancha qaytarish mumkin" ko'rsatiladi.
 */
import { useEffect, useRef, useState } from 'react';
import {
  Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  FormControlLabel, MenuItem, Paper, Switch, Table, TableBody, TableCell,
  TableContainer, TableHead, TablePagination, TableRow, TextField, Typography, useTheme,
} from '@mui/material';
import { AddRounded, SearchRounded } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import { errorMessage, returnApi } from '../api';
import { formatDateTime, money, qty as fmtQty } from '../utils/format';

export default function ReturnsPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [page, setPage] = useState(0);
  const [creating, setCreating] = useState(false);
  const [receiptNo, setReceiptNo] = useState('');
  const [sale, setSale] = useState(null);
  const [picked, setPicked] = useState({}); // { sale_item_id: qty }
  const [refundType, setRefundType] = useState('cash');
  const [restock, setRestock] = useState(true);
  const [reason, setReason] = useState('');
  const [canceling, setCanceling] = useState(null);

  const { data, isLoading } = useQuery({
    queryKey: ['returns', page],
    queryFn: () => returnApi.listSales({ page: page + 1, size: 50, include_canceled: true }),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['returns'] });
    queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
    queryClient.invalidateQueries({ queryKey: ['sales'] });
  };

  const findMutation = useMutation({
    mutationFn: (no) => returnApi.findByReceipt(no),
    onSuccess: (found) => {
      setSale(found);
      // Odatda butun chek qaytariladi — barcha satrlarni to'liq
      // miqdorda oldindan belgilaymiz, kassir kerakligini kamaytiradi.
      const initial = {};
      found.items.forEach((item) => {
        if (Number(item.returnable_qty) > 0) initial[item.sale_item_id] = Number(item.returnable_qty);
      });
      setPicked(initial);
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const createMutation = useMutation({
    mutationFn: (payload) => returnApi.createSale(payload),
    onSuccess: () => {
      toast.success(t('common.success'));
      closeCreate();
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => returnApi.cancelSale(id, {}),
    onSuccess: () => { toast.success(t('common.success')); setCanceling(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  // Savdo tarixidagi "Qaytarish" tugmasi `?receipt=` bilan keladi:
  // oynani ochib, chekni darhol topamiz. Parametr keyin olib tashlanadi —
  // aks holda sahifa yangilanganda oyna yana ochilib qolardi.
  const [params, setParams] = useSearchParams();
  const handledReceipt = useRef(null);
  useEffect(() => {
    const no = params.get('receipt');
    if (!no || handledReceipt.current === no) return;
    handledReceipt.current = no;
    setReceiptNo(no);
    setCreating(true);
    findMutation.mutate(no);
    const next = new URLSearchParams(params);
    next.delete('receipt');
    setParams(next, { replace: true });
  }, [params, setParams, findMutation]);

  const closeCreate = () => {
    setCreating(false); setSale(null); setReceiptNo(''); setPicked({}); setReason('');
  };

  const total = sale
    ? sale.items.reduce((sum, i) => sum + (picked[i.sale_item_id] || 0) * Number(i.price), 0)
    : 0;

  const items = data?.items || [];

  return (
    <Box>
      <PageHeader
        title={t('nav.returns')}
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
                <TableCell>{t('sale.receipt')}</TableCell>
                <TableCell>{t('sale.customer')}</TableCell>
                <TableCell>{t('common.reason')}</TableCell>
                <TableCell align="right">{t('common.amount')}</TableCell>
                <TableCell align="right">{t('common.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {items.map((doc) => (
                <TableRow key={doc.id} hover sx={{ opacity: doc.is_canceled ? 0.45 : 1 }}>
                  <TableCell className="num" sx={{ fontWeight: 700 }}>№{doc.doc_no}</TableCell>
                  <TableCell>{formatDateTime(doc.created_at)}</TableCell>
                  <TableCell>{doc.sale_receipt_no ? `№${doc.sale_receipt_no}` : '—'}</TableCell>
                  <TableCell>{doc.customer_name || '—'}</TableCell>
                  <TableCell>
                    <Typography variant="body2" color="text.secondary" noWrap sx={{ maxWidth: 180 }}>
                      {doc.reason || '—'}
                    </Typography>
                  </TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 700, color: c.warn }}>
                    {money(doc.total)}
                  </TableCell>
                  <TableCell align="right">
                    {!doc.is_canceled && (
                      <Button size="small" color="error" onClick={() => setCanceling(doc)}>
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

      <Dialog open={creating} onClose={closeCreate} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('nav.returns')}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'flex', gap: 1, mb: 2, pt: 0.5 }}>
            <TextField
              label={t('sale.receipt')} value={receiptNo}
              onChange={(e) => setReceiptNo(e.target.value.replace(/\D/g, ''))}
              fullWidth autoFocus
              onKeyDown={(e) => { if (e.key === 'Enter' && receiptNo) findMutation.mutate(receiptNo); }}
            />
            <Button variant="outlined" startIcon={<SearchRounded />}
              disabled={!receiptNo || findMutation.isPending}
              onClick={() => findMutation.mutate(receiptNo)}>
              {t('common.search')}
            </Button>
          </Box>

          {sale && (
            <>
              <Box sx={{ mb: 1.5, display: 'flex', gap: 1, alignItems: 'center' }}>
                <Chip size="small" label={formatDateTime(sale.created_at)} />
                {sale.customer_name && <Chip size="small" label={sale.customer_name} />}
                <Typography className="num" sx={{ ml: 'auto', fontWeight: 700 }}>{money(sale.total)}</Typography>
              </Box>

              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>{t('product.name')}</TableCell>
                    <TableCell align="right">Sotilgan</TableCell>
                    <TableCell align="right">Mumkin</TableCell>
                    <TableCell align="right" width={100}>Qaytarish</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {sale.items.map((item) => {
                    const max = Number(item.returnable_qty);
                    return (
                      <TableRow key={item.sale_item_id} sx={{ opacity: max > 0 ? 1 : 0.4 }}>
                        <TableCell>{item.product_name}</TableCell>
                        <TableCell align="right" className="num">{fmtQty(item.qty)}</TableCell>
                        <TableCell align="right" className="num">{fmtQty(max)}</TableCell>
                        <TableCell align="right">
                          <TextField
                            value={picked[item.sale_item_id] ?? 0}
                            disabled={max <= 0}
                            onChange={(e) => {
                              const v = Math.min(max, Number(e.target.value.replace(/[^\d.]/g, '')) || 0);
                              setPicked((p) => ({ ...p, [item.sale_item_id]: v }));
                            }}
                            variant="standard"
                            InputProps={{ disableUnderline: true }}
                            inputProps={{ inputMode: 'decimal', style: { textAlign: 'right', fontWeight: 700 } }}
                          />
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>

              <Box sx={{ display: 'grid', gap: 2, mt: 2 }}>
                <TextField select label="Pul qanday qaytariladi" value={refundType}
                  onChange={(e) => setRefundType(e.target.value)} fullWidth>
                  <MenuItem value="cash">{t('sale.cash')}</MenuItem>
                  <MenuItem value="card">{t('sale.card')}</MenuItem>
                  <MenuItem value="transfer">{t('sale.transfer')}</MenuItem>
                  {Number(sale.debt_remaining) > 0 && <MenuItem value="debt">{t('sale.debt')}</MenuItem>}
                </TextField>

                <FormControlLabel
                  control={<Switch checked={restock} onChange={(e) => setRestock(e.target.checked)} />}
                  label="Tovar qoldiqqa qaytsin"
                />

                <TextField label={t('common.reason')} value={reason}
                  onChange={(e) => setReason(e.target.value)} fullWidth />

                <Box sx={{ display: 'flex', justifyContent: 'space-between', p: 1.5,
                  borderRadius: '12px', bgcolor: c.surfaceAlt }}>
                  <Typography sx={{ fontWeight: 600 }}>{t('common.total')}</Typography>
                  <Typography className="num" sx={{ fontWeight: 800, color: c.warn }}>{money(total)}</Typography>
                </Box>
              </Box>
            </>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={closeCreate} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained" disabled={!sale || total <= 0 || createMutation.isPending}
            onClick={() => createMutation.mutate({
              sale_id: sale.sale_id,
              customer_id: sale.customer_id,
              refund_type: refundType,
              restock,
              reason: reason.trim() || null,
              items: sale.items
                .filter((i) => (picked[i.sale_item_id] || 0) > 0)
                .map((i) => ({
                  product_id: i.product_id,
                  sale_item_id: i.sale_item_id,
                  qty: picked[i.sale_item_id],
                })),
            })}
          >
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(canceling)} title={t('common.cancel')}
        text={`№${canceling?.doc_no} bekor qilinsinmi?`}
        danger loading={cancelMutation.isPending}
        onConfirm={() => cancelMutation.mutate(canceling.id)}
        onClose={() => setCanceling(null)}
      />
    </Box>
  );
}
