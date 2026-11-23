/**
 * Hisobdan chiqarish.
 *
 * Sabab MAJBURIY va ro'yxatdan tanlanadi: oy oxirida "nimaga qancha
 * yo'qotdik" degan savolga javob aynan sabablar bo'yicha guruhlashdan
 * chiqadi, erkin matn esa buni imkonsiz qilardi.
 */
import { useState } from 'react';
import {
  Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  MenuItem, Paper, Table, TableBody, TableCell, TableContainer, TableHead,
  TablePagination, TableRow, TextField, useTheme,
} from '@mui/material';
import { AddRounded } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import ProductLinesEditor from '../components/docs/ProductLinesEditor';
import { errorMessage, stockApi } from '../api';
import { formatDateTime, money } from '../utils/format';

const REASONS = ['damaged', 'expired', 'lost', 'theft', 'personal', 'other'];

export default function WriteOffPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [page, setPage] = useState(0);
  const [creating, setCreating] = useState(false);
  const [lines, setLines] = useState([]);
  const [reason, setReason] = useState('damaged');
  const [note, setNote] = useState('');
  const [canceling, setCanceling] = useState(null);

  const { data, isLoading } = useQuery({
    queryKey: ['write-offs', page],
    queryFn: () => stockApi.writeOffs({ page: page + 1, size: 50, include_canceled: true }),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['write-offs'] });
    queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
    queryClient.invalidateQueries({ queryKey: ['products'] });
  };

  const createMutation = useMutation({
    mutationFn: (payload) => stockApi.createWriteOff(payload),
    onSuccess: () => {
      toast.success(t('common.success'));
      setCreating(false); setLines([]); setNote('');
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => stockApi.cancelWriteOff(id, {}),
    onSuccess: () => { toast.success(t('common.success')); setCanceling(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const items = data?.items || [];

  return (
    <Box>
      <PageHeader
        title={t('nav.writeoff')}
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
                <TableCell>{t('common.reason')}</TableCell>
                <TableCell>{t('sale.soldBy')}</TableCell>
                <TableCell align="center">{t('sale.qty')}</TableCell>
                <TableCell align="right">Zarar</TableCell>
                <TableCell align="right">{t('common.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {items.map((doc) => (
                <TableRow key={doc.id} hover sx={{ opacity: doc.is_canceled ? 0.45 : 1 }}>
                  <TableCell className="num" sx={{ fontWeight: 700 }}>№{doc.doc_no}</TableCell>
                  <TableCell>{formatDateTime(doc.created_at)}</TableCell>
                  <TableCell>
                    <Chip size="small" label={t(`writeoffReason.${doc.reason}`)}
                      sx={{ bgcolor: `${c.danger}1A`, color: c.danger }} />
                  </TableCell>
                  <TableCell>{doc.created_by_name || '—'}</TableCell>
                  <TableCell align="center">{doc.items.length}</TableCell>
                  <TableCell align="right" className="num" sx={{ fontWeight: 700, color: c.danger }}>
                    {money(doc.total_cost)}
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

      <Dialog open={creating} onClose={() => setCreating(false)} maxWidth="md" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('nav.writeoff')}</DialogTitle>
        <DialogContent>
          <TextField select label={t('common.reason')} value={reason}
            onChange={(e) => setReason(e.target.value)} fullWidth sx={{ mb: 2, mt: 0.5 }}>
            {REASONS.map((r) => <MenuItem key={r} value={r}>{t(`writeoffReason.${r}`)}</MenuItem>)}
          </TextField>

          <ProductLinesEditor lines={lines} onChange={setLines} showTotal={false} />

          <TextField label={t('common.note')} value={note} onChange={(e) => setNote(e.target.value)}
            fullWidth multiline rows={2} sx={{ mt: 2 }} />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setCreating(false)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained" color="error"
            disabled={lines.length === 0 || createMutation.isPending}
            onClick={() => createMutation.mutate({
              reason, note: note.trim() || null,
              items: lines.map((l) => ({ product_id: l.product_id, qty: Number(l.qty) })),
            })}
          >
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(canceling)} title={t('common.cancel')}
        text={`№${canceling?.doc_no} bekor qilinsinmi? Tovar qoldiqqa qaytadi.`}
        danger loading={cancelMutation.isPending}
        onConfirm={() => cancelMutation.mutate(canceling.id)}
        onClose={() => setCanceling(null)}
      />
    </Box>
  );
}
