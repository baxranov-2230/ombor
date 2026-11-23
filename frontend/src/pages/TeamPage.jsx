/**
 * Xodimlar va ruxsatlar.
 *
 * Kalit YARATILGANDA bir marta to'liq ko'rsatiladi va keyin faqat
 * oxirgi 4 belgisi ko'rinadi: ekranda ochiq turgan kalitni yonidagi
 * odam ham o'qiy oladi.
 */
import { useState } from 'react';
import {
  Alert, Box, Button, Checkbox, Chip, Dialog, DialogActions, DialogContent,
  DialogTitle, Divider, FormControlLabel, IconButton, Paper, TextField,
  Typography, useTheme,
} from '@mui/material';
import {
  AddRounded, ContentCopyRounded, DevicesOutlined, EditOutlined,
  KeyRounded, DeleteOutlineRounded,
} from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import { errorMessage, teamApi } from '../api';
import { formatDateTime } from '../utils/format';
import useUiStore from '../store/uiStore';

const GROUP_ORDER = ['sale', 'report', 'stock', 'finance', 'system'];

export default function TeamPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const lang = useUiStore((s) => s.lang);

  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ full_name: '', role_title: '', phone: '', device_limit: 1, permissions: {} });
  const [newKey, setNewKey] = useState(null);
  const [devicesOf, setDevicesOf] = useState(null);
  const [deleting, setDeleting] = useState(null);

  const { data: workers = [], isLoading } = useQuery({
    queryKey: ['team'],
    queryFn: teamApi.list,
  });

  const { data: permissions = [] } = useQuery({
    queryKey: ['permissions'],
    queryFn: teamApi.permissions,
  });

  const { data: devices = [] } = useQuery({
    queryKey: ['devices', devicesOf?.id],
    queryFn: () => teamApi.devices(devicesOf.id),
    enabled: Boolean(devicesOf),
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['team'] });

  const saveMutation = useMutation({
    mutationFn: (payload) =>
      editing?.id ? teamApi.update(editing.id, payload) : teamApi.create(payload),
    onSuccess: (res) => {
      setEditing(null);
      invalidate();
      // Yangi xodim yaratilganda javobda kalit keladi — uni bir marta
      // ko'rsatamiz.
      if (res?.access_key) setNewKey(res);
      else toast.success(t('common.success'));
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const keyMutation = useMutation({
    mutationFn: (id) => teamApi.newKey(id),
    onSuccess: (res) => { setNewKey(res); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => teamApi.remove(id),
    onSuccess: (res) => { toast.success(res.detail); setDeleting(null); invalidate(); },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const revokeMutation = useMutation({
    mutationFn: (id) => teamApi.revokeDevice(id),
    onSuccess: () => {
      toast.success(t('common.success'));
      queryClient.invalidateQueries({ queryKey: ['devices'] });
      invalidate();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const open = (worker) => {
    setEditing(worker || {});
    if (worker) {
      setForm({
        full_name: worker.full_name,
        role_title: worker.role_title || '',
        phone: worker.phone || '',
        device_limit: worker.device_limit,
        permissions: { ...worker.permissions },
      });
    } else {
      // Yangi xodimga sukut bo'yicha ruxsatlar.
      const defaults = {};
      permissions.forEach((p) => { defaults[p.code] = p.default; });
      setForm({ full_name: '', role_title: '', phone: '', device_limit: 1, permissions: defaults });
    }
  };

  const copyKey = (key) => {
    navigator.clipboard?.writeText(key).then(
      () => toast.success(t('team.copied')),
      () => toast.error(t('common.error')),
    );
  };

  if (isLoading) return <LoadingScreen />;

  const grouped = GROUP_ORDER
    .map((group) => ({ group, items: permissions.filter((p) => p.group === group) }))
    .filter((g) => g.items.length > 0);

  return (
    <Box>
      <PageHeader
        title={t('nav.team')}
        subtitle={`${workers.length} ${t('common.rows')}`}
        actions={
          <Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
            {t('team.addWorker')}
          </Button>
        }
      />

      {workers.length === 0 ? (
        <EmptyState
          title={t('common.empty')} hint={t('auth.keyHint')}
          action={<Button variant="contained" startIcon={<AddRounded />} onClick={() => open(null)}>
            {t('team.addWorker')}
          </Button>}
        />
      ) : (
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 1.5 }}>
          {workers.map((w) => (
            <Paper key={w.id} sx={{ p: 2, borderRadius: '14px', bgcolor: c.surface, opacity: w.is_active ? 1 : 0.55 }}>
              <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1, mb: 1 }}>
                <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                  <Typography sx={{ fontWeight: 600 }} noWrap>{w.full_name}</Typography>
                  <Typography variant="caption">{w.role_title || t('team.worker')}</Typography>
                </Box>
                {!w.is_active && <Chip size="small" label={t('team.blocked')}
                  sx={{ bgcolor: `${c.danger}1F`, color: c.danger }} />}
              </Box>

              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.25 }}>
                <KeyRounded sx={{ fontSize: 16, color: c.textMuted }} />
                <Typography variant="caption" className="num" sx={{ fontFamily: 'monospace' }}>
                  {w.access_key_hint || '—'}
                </Typography>
                <Typography variant="caption" sx={{ ml: 'auto' }}>
                  {w.last_login_at ? formatDateTime(w.last_login_at) : t('team.neverLoggedIn')}
                </Typography>
              </Box>

              <Box sx={{ display: 'flex', gap: 0.5 }}>
                <Button size="small" startIcon={<EditOutlined />} onClick={() => open(w)} sx={{ flexGrow: 1 }}>
                  {t('common.edit')}
                </Button>
                <IconButton size="small" onClick={() => keyMutation.mutate(w.id)} title={t('team.newKey')}>
                  <KeyRounded fontSize="small" />
                </IconButton>
                <IconButton size="small" onClick={() => setDevicesOf(w)} title={t('team.devices')}>
                  <DevicesOutlined fontSize="small" />
                </IconButton>
                <IconButton size="small" onClick={() => setDeleting(w)} sx={{ color: c.danger }}>
                  <DeleteOutlineRounded fontSize="small" />
                </IconButton>
              </Box>
            </Paper>
          ))}
        </Box>
      )}

      {/* Xodim formasi */}
      <Dialog open={editing !== null} onClose={() => setEditing(null)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>
          {editing?.id ? t('common.edit') : t('team.addWorker')}
        </DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gap: 2, pt: 0.5, mb: 2 }}>
            <TextField label={t('auth.fullName')} value={form.full_name}
              onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))} autoFocus fullWidth />
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
              <TextField label={t('team.role')} value={form.role_title}
                onChange={(e) => setForm((f) => ({ ...f, role_title: e.target.value }))} fullWidth />
              <TextField label={t('team.deviceLimit')} value={form.device_limit} type="number"
                onChange={(e) => setForm((f) => ({ ...f, device_limit: Number(e.target.value) || 1 }))}
                fullWidth inputProps={{ min: 1, max: 10 }} />
            </Box>
          </Box>

          <Divider sx={{ borderColor: c.border, mb: 1.5 }}>
            <Typography variant="caption">{t('team.permissions')}</Typography>
          </Divider>

          {grouped.map(({ group, items }) => (
            <Box key={group} sx={{ mb: 1.5 }}>
              <Typography variant="caption" sx={{
                display: 'block', fontWeight: 700, textTransform: 'uppercase',
                letterSpacing: '0.06em', mb: 0.5, color: c.accent,
              }}>
                {t(`team.group${group[0].toUpperCase()}${group.slice(1)}`)}
              </Typography>
              <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
                {items.map((p) => (
                  <FormControlLabel
                    key={p.code}
                    control={
                      <Checkbox
                        size="small"
                        checked={Boolean(form.permissions[p.code])}
                        onChange={(e) =>
                          setForm((f) => ({ ...f, permissions: { ...f.permissions, [p.code]: e.target.checked } }))
                        }
                      />
                    }
                    label={<Typography variant="body2">{lang === 'ru' ? p.label_ru : p.label_uz}</Typography>}
                  />
                ))}
              </Box>
            </Box>
          ))}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setEditing(null)} color="inherit">{t('common.cancel')}</Button>
          <Button variant="contained" disabled={!form.full_name.trim() || saveMutation.isPending}
            onClick={() => saveMutation.mutate({
              full_name: form.full_name.trim(),
              role_title: form.role_title.trim() || null,
              phone: form.phone.trim() || null,
              device_limit: form.device_limit,
              permissions: form.permissions,
            })}>
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Kalit — bir martalik ko'rsatish */}
      <Dialog open={Boolean(newKey)} onClose={() => setNewKey(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('team.accessKey')}</DialogTitle>
        <DialogContent>
          <Alert severity="warning" sx={{ mb: 2, borderRadius: '12px' }}>
            {t('team.keyWarning')}
          </Alert>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
            {newKey?.full_name}
          </Typography>
          <Paper sx={{
            p: 2, borderRadius: '12px', bgcolor: c.surfaceAlt, textAlign: 'center',
            fontFamily: 'monospace', fontSize: '1.15rem', fontWeight: 700, letterSpacing: '0.06em',
          }}>
            {newKey?.access_key}
          </Paper>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setNewKey(null)} color="inherit">{t('common.close')}</Button>
          <Button variant="contained" startIcon={<ContentCopyRounded />}
            onClick={() => copyKey(newKey.access_key)}>
            {t('team.copyKey')}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Qurilmalar */}
      <Dialog open={Boolean(devicesOf)} onClose={() => setDevicesOf(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('team.devices')} · {devicesOf?.full_name}</DialogTitle>
        <DialogContent>
          {devices.length === 0 ? (
            <Typography variant="body2" color="text.secondary">{t('common.empty')}</Typography>
          ) : (
            devices.map((d) => (
              <Box key={d.id} sx={{
                display: 'flex', alignItems: 'center', gap: 1, py: 1.25,
                borderBottom: `1px solid ${c.border}`,
              }}>
                <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                  <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap>
                    {d.label || d.device_uid.slice(0, 16)}
                  </Typography>
                  <Typography variant="caption">
                    {d.last_seen_at ? formatDateTime(d.last_seen_at) : '—'}
                  </Typography>
                </Box>
                <IconButton size="small" onClick={() => revokeMutation.mutate(d.id)} sx={{ color: c.danger }}>
                  <DeleteOutlineRounded fontSize="small" />
                </IconButton>
              </Box>
            ))
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5 }}>
          <Button onClick={() => setDevicesOf(null)}>{t('common.close')}</Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deleting)} title={t('common.delete')}
        text={t('common.deleteConfirm', { name: deleting?.full_name })}
        danger loading={deleteMutation.isPending}
        onConfirm={() => deleteMutation.mutate(deleting.id)}
        onClose={() => setDeleting(null)}
      />
    </Box>
  );
}
