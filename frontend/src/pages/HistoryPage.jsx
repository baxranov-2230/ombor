/**
 * Savdo tarixi.
 *
 * Har bir qator bosilganda chek ochiladi — kassir uni qayta chop
 * etishi yoki bekor qilishi mumkin. Bekor qilingan cheklar
 * ro'yxatdan YO'QOLMAYDI, chizilgan matn bilan qoladi: raqamlar
 * uzluksiz ekanini ko'rsatish uchun.
 */
import { useState } from 'react';
import {
  Box,
  Button,
  Chip,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
  TextField,
  Typography,
  useTheme,
} from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import ReceiptDialog from '../components/sale/ReceiptDialog';
import ConfirmDialog from '../components/common/ConfirmDialog';
import { errorMessage, saleApi } from '../api';
import { formatDateTime, isoDate, money } from '../utils/format';
import useAuthStore from '../store/authStore';

const PAYMENT_TONES = {
  cash: 'accent', card: 'info', transfer: 'violet', debt: 'warn', mixed: 'textMuted',
};

export default function HistoryPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const store = useAuthStore((s) => s.store);
  const can = useAuthStore((s) => s.can);
  const canCancel = can('can_manage_sales') || can('can_cancel');
  const canReturn = can('can_manage_returns');
  const navigate = useNavigate();

  const today = isoDate(new Date());
  const [dateFrom, setDateFrom] = useState(today);
  const [dateTo, setDateTo] = useState(today);
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(50);
  const [openSale, setOpenSale] = useState(null);
  const [canceling, setCanceling] = useState(null);
  const [reason, setReason] = useState('');

  const { data, isLoading } = useQuery({
    queryKey: ['sales', dateFrom, dateTo, page, size],
    queryFn: () =>
      saleApi.list({
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        include_canceled: true,
        page: page + 1,
        size,
      }),
  });

  const cancelMutation = useMutation({
    mutationFn: ({ id, reason: text }) => saleApi.cancel(id, { reason: text }),
    onSuccess: () => {
      toast.success(t('common.success'));
      setCanceling(null);
      setReason('');
      queryClient.invalidateQueries({ queryKey: ['sales'] });
      queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const items = data?.items || [];
  const totalSum = items.filter((s) => !s.is_canceled).reduce((sum, s) => sum + Number(s.total), 0);

  return (
    <Box>
      <PageHeader
        title={t('nav.history')}
        subtitle={data ? `${data.total} ${t('common.rows')} · ${money(totalSum)} ${store?.currency}` : undefined}
        actions={
          <Box sx={{ display: 'flex', gap: 1 }}>
            <TextField
              type="date" size="small" label={t('common.from')} value={dateFrom}
              onChange={(e) => { setDateFrom(e.target.value); setPage(0); }}
              InputLabelProps={{ shrink: true }}
            />
            <TextField
              type="date" size="small" label={t('common.to')} value={dateTo}
              onChange={(e) => { setDateTo(e.target.value); setPage(0); }}
              InputLabelProps={{ shrink: true }}
            />
          </Box>
        }
      />

      <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('sale.receipt')}</TableCell>
                <TableCell>{t('common.date')}</TableCell>
                <TableCell>{t('sale.soldBy')}</TableCell>
                <TableCell>{t('sale.customer')}</TableCell>
                <TableCell align="center">{t('common.status')}</TableCell>
                <TableCell align="right">{t('sale.total')}</TableCell>
                <TableCell align="right">{t('common.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {items.map((sale) => {
                const tone = c[PAYMENT_TONES[sale.payment_type] || 'textMuted'];
                return (
                  <TableRow
                    key={sale.id}
                    hover
                    onClick={() => saleApi.get(sale.id).then(setOpenSale)}
                    sx={{
                      cursor: 'pointer',
                      opacity: sale.is_canceled ? 0.45 : 1,
                      '& td': sale.is_canceled ? { textDecoration: 'line-through' } : undefined,
                    }}
                  >
                    <TableCell className="num" sx={{ fontWeight: 700 }}>№{sale.receipt_no}</TableCell>
                    <TableCell>
                      <Typography variant="body2">{formatDateTime(sale.created_at)}</Typography>
                    </TableCell>
                    <TableCell>{sale.seller_name || '—'}</TableCell>
                    <TableCell>{sale.customer_name || '—'}</TableCell>
                    <TableCell align="center">
                      <Chip
                        size="small"
                        label={t(`sale.${sale.payment_type}`)}
                        sx={{ bgcolor: `${tone}1F`, color: tone, border: `1px solid ${tone}44` }}
                      />
                      {Number(sale.debt_remaining) > 0 && (
                        <Chip
                          size="small"
                          label={money(sale.debt_remaining)}
                          sx={{ ml: 0.5, bgcolor: `${c.warn}1F`, color: c.warn }}
                        />
                      )}
                    </TableCell>
                    <TableCell align="right" className="num" sx={{ fontWeight: 700 }}>
                      {money(sale.total)}
                    </TableCell>
                    <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                      {/* Qaytarish shu chekning o'zidan boshlanadi: chek raqami
                          Qaytarishlar yorlig'iga uzatiladi va u yerda chek
                          avtomatik topiladi — kassir raqamni qayta yozmaydi. */}
                      {canReturn && !sale.is_canceled && (
                        <Button
                          size="small"
                          onClick={(e) => {
                            e.stopPropagation();
                            navigate(`/history?tab=returns&receipt=${sale.receipt_no}`);
                          }}
                        >
                          {t('nav.returnAction')}
                        </Button>
                      )}
                      {canCancel && !sale.is_canceled && (
                        <Button
                          size="small"
                          color="error"
                          onClick={(e) => { e.stopPropagation(); setCanceling(sale); }}
                        >
                          {t('common.cancel')}
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>

        {items.length === 0 && !isLoading && <EmptyState title={t('stats.noData')} />}

        <TablePagination
          component="div"
          count={data?.total || 0}
          page={page}
          onPageChange={(_, p) => setPage(p)}
          rowsPerPage={size}
          onRowsPerPageChange={(e) => { setSize(Number(e.target.value)); setPage(0); }}
          rowsPerPageOptions={[25, 50, 100]}
          sx={{ borderTop: `1px solid ${c.border}` }}
        />
      </Paper>

      <ReceiptDialog sale={openSale} store={store} open={Boolean(openSale)} onClose={() => setOpenSale(null)} />

      <ConfirmDialog
        open={Boolean(canceling)}
        title={`${t('common.cancel')} №${canceling?.receipt_no}`}
        text={
          <TextField
            autoFocus fullWidth label={t('common.reason')} value={reason}
            onChange={(e) => setReason(e.target.value)} sx={{ mt: 1 }}
          />
        }
        danger
        loading={cancelMutation.isPending}
        onConfirm={() => cancelMutation.mutate({ id: canceling.id, reason: reason.trim() || 'Bekor qilindi' })}
        onClose={() => { setCanceling(null); setReason(''); }}
      />
    </Box>
  );
}
