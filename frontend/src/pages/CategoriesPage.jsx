/**
 * Kategoriyalar.
 *
 * Ro'yxatda har birining rangi va tovarlar soni ko'rinadi: rang
 * kassadagi chiplarda ishlatiladi, son esa bo'sh kategoriyalarni
 * darhol ko'rsatadi.
 */
import { useState } from 'react';
import {
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Paper,
  TextField,
  Typography,
  useTheme,
} from '@mui/material';
import { AddRounded, DeleteOutlineRounded, EditOutlined } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import { categoryApi, errorMessage } from '../api';
import { CATEGORY_COLORS, colorForName } from '../theme';

export default function CategoriesPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [form, setForm] = useState({ name: '', color: '' });

  const { data: categories = [], isLoading } = useQuery({
    queryKey: ['categories', 'all'],
    queryFn: () => categoryApi.list({ only_active: false }),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['categories'] });
    queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
  };

  const saveMutation = useMutation({
    mutationFn: (payload) =>
      editing?.id ? categoryApi.update(editing.id, payload) : categoryApi.create(payload),
    onSuccess: () => {
      toast.success(t('common.success'));
      setEditing(null);
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => categoryApi.remove(id),
    onSuccess: (res) => {
      toast.success(res.detail);
      setDeleting(null);
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const open = (category) => {
    setEditing(category || {});
    setForm({ name: category?.name || '', color: category?.color || '' });
  };

  if (isLoading) return <LoadingScreen />;

  return (
    <Box>
      <PageHeader
        title={t('nav.categories')}
        subtitle={`${categories.length} ${t('common.rows')}`}
        actions={
          <Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
            {t('common.add')}
          </Button>
        }
      />

      {categories.length === 0 ? (
        <EmptyState
          title={t('common.empty')}
          hint={t('product.emptyHint')}
          action={
            <Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
              {t('common.add')}
            </Button>
          }
        />
      ) : (
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 1.5 }}>
          {categories.map((cat) => {
            const tone = cat.color || colorForName(cat.name);
            return (
              <Paper
                key={cat.id}
                sx={{
                  p: 2,
                  borderRadius: '14px',
                  bgcolor: c.surface,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 1.5,
                  borderLeft: `3px solid ${tone}`,
                }}
              >
                <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                  <Typography sx={{ fontWeight: 600 }} noWrap>{cat.name}</Typography>
                  <Typography variant="caption">
                    {cat.product_count} {t('nav.products').toLowerCase()}
                  </Typography>
                </Box>
                <IconButton size="small" onClick={() => open(cat)}>
                  <EditOutlined fontSize="small" />
                </IconButton>
                <IconButton size="small" onClick={() => setDeleting(cat)} sx={{ color: c.danger }}>
                  <DeleteOutlineRounded fontSize="small" />
                </IconButton>
              </Paper>
            );
          })}
        </Box>
      )}

      <Dialog open={editing !== null} onClose={() => setEditing(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>
          {editing?.id ? t('common.edit') : t('common.add')}
        </DialogTitle>
        <DialogContent>
          <TextField
            label={t('common.name')}
            value={form.name}
            onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
            fullWidth
            autoFocus
            sx={{ mt: 0.5, mb: 2.5 }}
          />

          <Typography variant="caption" sx={{ display: 'block', mb: 1 }}>
            Rang
          </Typography>
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
            {CATEGORY_COLORS.map((color) => (
              <Box
                key={color}
                onClick={() => setForm((f) => ({ ...f, color }))}
                sx={{
                  width: 32,
                  height: 32,
                  borderRadius: '9px',
                  bgcolor: color,
                  cursor: 'pointer',
                  // Tanlangan rang oq halqa bilan ajratiladi — qora
                  // fonda quyuq chegara ko'rinmaydi.
                  outline: form.color === color ? `2px solid ${c.text}` : 'none',
                  outlineOffset: 2,
                }}
              />
            ))}
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setEditing(null)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained"
            disabled={!form.name.trim() || saveMutation.isPending}
            onClick={() => saveMutation.mutate({ name: form.name.trim(), color: form.color || null })}
          >
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deleting)}
        title={t('common.delete')}
        text={t('common.deleteConfirm', { name: deleting?.name })}
        danger
        loading={deleteMutation.isPending}
        onConfirm={() => deleteMutation.mutate(deleting.id)}
        onClose={() => setDeleting(null)}
      />
    </Box>
  );
}
