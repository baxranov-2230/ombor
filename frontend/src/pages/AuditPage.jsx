/**
 * Inventarizatsiya.
 *
 * Hujjat avval QORALAMA bo'lib tuziladi: sanash bir necha soat davom
 * etishi mumkin va shu vaqt ichida savdo to'xtab qolmasligi kerak.
 * Tasdiqlanganda qoldiqlar sanoq natijasiga tenglashadi.
 */
import { useState } from 'react';
import {
  Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  Paper, Table, TableBody, TableCell, TableContainer, TableHead,
  TablePagination, TableRow, TextField, Typography, useTheme,
} from '@mui/material';
import { AddRounded, CheckCircleOutlineRounded } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import ProductLinesEditor from '../components/docs/ProductLinesEditor';
import { errorMessage, stockApi } from '../api';
import { formatDateTime, money, qty as fmtQty } from '../utils/format';

export default function AuditPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [page, setPage] = useState(0);
  const [creating, setCreating] = useState(false);
  const [lines, setLines] = useState([]);
  const [title, setTitle] = useState('');
  const [detail, setDetail] = useState(null);
  const [applying, setApplying] = useState(null);

  const { data, isLoading } = useQuery({
    queryKey: ['audits', page],
    queryFn: () => stockApi.audits({ page: page + 1, size: 50, include_canceled: true }),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['audits'] });
    queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
    queryClient.invalidateQueries({ queryKey: ['products'] });
  };

  const createMutation = useMutation({
    mutationFn: (payload) => stockApi.createAudit(payload),
    onSuccess: () => {
      toast.success(t('common.success'));
      setCreating(false); setLines([]); setTitle('');
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const applyMutation = useMutation({
    mutationFn: (id) => stockApi.applyAudit(id),
    onSuccess: () => { toast.success(t('common.success')); setApplying(null); setDetail(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const items = data?.items || [];

  return (
    <Box>
      <PageHeader
        title={t('nav.audit')}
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
                <TableCell>{t('common.name')}</TableCell>
                <TableCell>{t('common.date')}</TableCell>
                <TableCell align="center">{t('common.status')}</TableCell>
                <TableCell align="right">Kamomad</TableCell>
                <TableCell align="right">Ortiqcha</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {items.map((doc) => (
                <TableRow key={doc.id} hover onClick={() => setDetail(doc)}
                  sx={{ cursor: 'pointer', opacity: doc.is_canceled ? 0.45 : 1 }}>
                  <TableCell className="num" sx={{ fontWeight: 700 }}>№{doc.doc_no}</TableCell>
                  <TableCell>{doc.title || '—'}</TableCell>
                  <TableCell>{formatDateTime(doc.created_at)}</TableCell>
                  <TableCell align="center">
                    <Chip
                      size="small"
                      label={doc.is_applied ? t('common.confirm') : 'Qoralama'}
                      sx={{
                        bgcolor: doc.is_applied ? `${c.accent}1F` : `${c.warn}1F`,
                        color: doc.is_applied ? c.accent : c.warn,
                      }}
                    />
                  </TableCell>
                  <TableCell align="right" className="num" sx={{ color: c.danger }}>
                    {Number(doc.shortage_total) > 0 ? money(doc.shortage_total) : '—'}
                  </TableCell>
                  <TableCell align="right" className="num" sx={{ color: c.accent }}>
                    {Number(doc.surplus_total) > 0 ? money(doc.surplus_total) : '—'}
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
        <DialogTitle sx={{ fontWeight: 700 }}>{t('nav.audit')}</DialogTitle>
        <DialogContent>
          <TextField label={t('common.name')} value={title} onChange={(e) => setTitle(e.target.value)}
            fullWidth sx={{ mb: 2, mt: 0.5 }} placeholder="Oylik sanoq" />
          <ProductLinesEditor
            lines={lines} onChange={setLines} showTotal={false}
            columns={[{ key: 'actual_qty', label: 'Sanoqda', defaultFrom: 'stock' }]}
          />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setCreating(false)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="outlined" disabled={lines.length === 0 || createMutation.isPending}
            onClick={() => createMutation.mutate({
              title: title.trim() || null, apply_now: false,
              items: lines.map((l) => ({ product_id: l.product_id, actual_qty: Number(l.actual_qty) || 0 })),
            })}
          >
            Qoralama
          </Button>
          <Button
            variant="contained" disabled={lines.length === 0 || createMutation.isPending}
            onClick={() => createMutation.mutate({
              title: title.trim() || null, apply_now: true,
              items: lines.map((l) => ({ product_id: l.product_id, actual_qty: Number(l.actual_qty) || 0 })),
            })}
          >
            {t('common.confirm')}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={Boolean(detail)} onClose={() => setDetail(null)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>№{detail?.doc_no} · {detail?.title || ''}</DialogTitle>
        <DialogContent>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('product.name')}</TableCell>
                <TableCell align="right">Hisobda</TableCell>
                <TableCell align="right">Sanoqda</TableCell>
                <TableCell align="right">Farq</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {(detail?.items || []).map((item) => {
                const diff = Number(item.diff_qty);
                return (
                  <TableRow key={item.id}>
                    <TableCell>{item.product_name}</TableCell>
                    <TableCell align="right" className="num">{fmtQty(item.expected_qty)}</TableCell>
                    <TableCell align="right" className="num">{fmtQty(item.actual_qty)}</TableCell>
                    <TableCell align="right" className="num"
                      sx={{ fontWeight: 700, color: diff < 0 ? c.danger : diff > 0 ? c.accent : c.textMuted }}>
                      {diff > 0 ? '+' : ''}{fmtQty(diff)}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setDetail(null)} color="inherit">{t('common.close')}</Button>
          {detail && !detail.is_applied && !detail.is_canceled && (
            <Button variant="contained" startIcon={<CheckCircleOutlineRounded />}
              onClick={() => setApplying(detail)}>
              {t('common.confirm')}
            </Button>
          )}
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(applying)} title={t('common.confirm')}
        text="Qoldiqlar sanoq natijasiga tenglashtiriladi. Bu amalni orqaga qaytarib bo'lmaydi."
        loading={applyMutation.isPending}
        onConfirm={() => applyMutation.mutate(applying.id)}
        onClose={() => setApplying(null)}
      />
    </Box>
  );
}
