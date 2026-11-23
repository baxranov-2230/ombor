/**
 * Onlayn buyurtmalar.
 *
 * Yangi buyurtmalar tepada — ular javob kutayapti. Holat
 * ketma-ketligi: yangi → qabul qilindi → tayyor → yetkazildi.
 * «Yetkazildi» ga o'tishda chek yaratiladi va qoldiq kamayadi.
 */
import { useState } from 'react';
import {
  Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  Paper, Table, TableBody, TableCell, TableHead, TableRow, Typography, useTheme,
} from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import { errorMessage, orderApi } from '../api';
import { formatDateTime, money, qty as fmtQty } from '../utils/format';

const NEXT_STATUS = { new: 'accepted', accepted: 'ready', ready: 'delivered' };

export default function OrdersPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [filter, setFilter] = useState('');
  const [detail, setDetail] = useState(null);

  const { data, isLoading } = useQuery({
    queryKey: ['orders', filter],
    queryFn: () => orderApi.list({ status: filter || undefined, size: 100 }),
    // Yangi buyurtma kelganini operator tez bilishi kerak.
    refetchInterval: 60_000,
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }) => orderApi.setStatus(id, { status }),
    onSuccess: () => {
      toast.success(t('common.success'));
      setDetail(null);
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const tones = {
    new: c.info, accepted: c.warn, ready: c.violet,
    delivered: c.accent, canceled: c.danger,
  };

  if (isLoading) return <LoadingScreen />;

  const items = data?.items || [];

  return (
    <Box>
      <PageHeader
        title={t('nav.orders')}
        subtitle={data ? `${data.total} ${t('common.rows')}` : undefined}
        actions={
          <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap' }}>
            {['', 'new', 'accepted', 'ready', 'delivered'].map((s) => (
              <Chip
                key={s || 'all'}
                label={s ? t(`orderStatus.${s}`) : t('common.all')}
                onClick={() => setFilter(s)}
                sx={{
                  cursor: 'pointer',
                  bgcolor: filter === s ? `${c.accent}26` : c.surface,
                  color: filter === s ? c.accent : c.textMuted,
                  border: `1px solid ${filter === s ? `${c.accent}66` : c.border}`,
                }}
              />
            ))}
          </Box>
        }
      />

      {items.length === 0 ? (
        <EmptyState title={t('common.empty')} hint={t('settings.shop')} />
      ) : (
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 1.5 }}>
          {items.map((order) => (
            <Paper
              key={order.id}
              onClick={() => setDetail(order)}
              sx={{
                p: 2, borderRadius: '14px', bgcolor: c.surface, cursor: 'pointer',
                borderLeft: `3px solid ${tones[order.status]}`,
                '&:hover': { borderColor: tones[order.status] },
              }}
            >
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
                <Typography sx={{ fontWeight: 700 }}>№{order.order_no}</Typography>
                <Chip size="small" label={t(`orderStatus.${order.status}`)}
                  sx={{ bgcolor: `${tones[order.status]}1F`, color: tones[order.status] }} />
                <Typography className="num" sx={{ ml: 'auto', fontWeight: 700 }}>
                  {money(order.total)}
                </Typography>
              </Box>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{order.customer_name}</Typography>
              <Typography variant="caption" sx={{ display: 'block' }}>
                {order.customer_phone} · {order.items.length} ta tovar
              </Typography>
              <Typography variant="caption" sx={{ display: 'block', opacity: 0.7 }}>
                {formatDateTime(order.created_at)}
              </Typography>
            </Paper>
          ))}
        </Box>
      )}

      <Dialog open={Boolean(detail)} onClose={() => setDetail(null)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>
          №{detail?.order_no} · {detail && t(`orderStatus.${detail.status}`)}
        </DialogTitle>
        <DialogContent>
          <Box sx={{ mb: 2 }}>
            <Typography sx={{ fontWeight: 600 }}>{detail?.customer_name}</Typography>
            <Typography variant="body2" color="text.secondary">{detail?.customer_phone}</Typography>
            {detail?.delivery_address && (
              <Typography variant="body2" color="text.secondary">{detail.delivery_address}</Typography>
            )}
            {detail?.comment && (
              <Typography variant="body2" sx={{ mt: 1, fontStyle: 'italic' }}>{detail.comment}</Typography>
            )}
          </Box>

          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('product.name')}</TableCell>
                <TableCell align="right">{t('sale.qty')}</TableCell>
                <TableCell align="right">{t('common.total')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {(detail?.items || []).map((item) => (
                <TableRow key={item.id}>
                  <TableCell>{item.product_name}</TableCell>
                  <TableCell align="right" className="num">{fmtQty(item.qty)}</TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 600 }}>{money(item.total)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          <Box sx={{ mt: 2, display: 'flex', justifyContent: 'space-between' }}>
            <Typography sx={{ fontWeight: 700 }}>{t('common.total')}</Typography>
            <Typography className="num" sx={{ fontWeight: 800, color: c.accent }}>
              {money(detail?.total)}
            </Typography>
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setDetail(null)} color="inherit">{t('common.close')}</Button>
          {detail && !['delivered', 'canceled'].includes(detail.status) && (
            <>
              <Button color="error"
                onClick={() => statusMutation.mutate({ id: detail.id, status: 'canceled' })}>
                {t('common.cancel')}
              </Button>
              <Button variant="contained" disabled={statusMutation.isPending}
                onClick={() => statusMutation.mutate({ id: detail.id, status: NEXT_STATUS[detail.status] })}>
                {t(`orderStatus.${NEXT_STATUS[detail.status]}`)}
              </Button>
            </>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  );
}
