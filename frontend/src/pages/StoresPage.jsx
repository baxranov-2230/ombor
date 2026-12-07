/**
 * Asosiy admin: do'konlar.
 *
 * Admin shu yerda do'kon ochadi (turini tanlab — kategoriyalar va o'lchov
 * birliklari shunga qarab tayyorlanadi), to'lovni belgilaydi, do'konni
 * bloklaydi yoki butunlay o'chiradi. Kassa, tovarlar va hisobotlar
 * adminga ko'rinmaydi — ular do'kon egasining ishi.
 */
import { useMemo, useState } from 'react';
import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  Divider, FormControlLabel, IconButton, InputAdornment, MenuItem, Paper, Switch,
  TextField, Tooltip, Typography, useTheme,
} from '@mui/material';
import {
  AddRounded, BlockOutlined, CheckCircleOutline, CheckroomOutlined,
  CleaningServicesOutlined, ConstructionOutlined, DeleteOutlineRounded, DevicesOutlined,
  DirectionsCarOutlined, EditNoteOutlined, EditOutlined, LocalGroceryStoreOutlined,
  LocalPharmacyOutlined, PaymentsOutlined, SearchRounded, SpaOutlined, StorefrontOutlined,
  UndoRounded, WorkspacePremiumOutlined, HourglassBottomOutlined, ErrorOutlineRounded,
  TrendingUpRounded,
} from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import StatCard from '../components/common/StatCard';
import { adminApi, errorMessage } from '../api';
import { formatDate, money } from '../utils/format';
import useUiStore from '../store/uiStore';

const TYPE_ICONS = {
  CleaningServices: CleaningServicesOutlined,
  LocalGroceryStore: LocalGroceryStoreOutlined,
  Checkroom: CheckroomOutlined,
  Construction: ConstructionOutlined,
  LocalPharmacy: LocalPharmacyOutlined,
  Spa: SpaOutlined,
  Devices: DevicesOutlined,
  EditNote: EditNoteOutlined,
  DirectionsCar: DirectionsCarOutlined,
  Storefront: StorefrontOutlined,
};

const FILTERS = ['all', 'active', 'blocked', 'premium', 'trial', 'expired', 'free'];
const MONTH_OPTIONS = [1, 3, 6, 12];

const EMPTY_CREATE = {
  name: '',
  store_type: '',
  phone: '',
  address: '',
  with_categories: true,
  trial_days: 14,
  owner_full_name: '',
  owner_email: '',
  owner_password: '',
  owner_phone: '',
};

/** Sanaga oy qo'shish — backenddagi `add_months` bilan bir xil qoida. */
function addMonths(isoDate, months) {
  const [y, m, d] = isoDate.split('-').map(Number);
  const index = m - 1 + months;
  const year = y + Math.floor(index / 12);
  const month = (index % 12) + 1;
  const lastDay = new Date(year, month, 0).getDate();
  const day = Math.min(d, lastDay);
  return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

const todayIso = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
};

function TypeIcon({ type, size = 22 }) {
  const Icon = TYPE_ICONS[type?.icon] || StorefrontOutlined;
  return <Icon sx={{ fontSize: size }} />;
}

/** Tarif holati belgisi: Premium / Sinov / Muddati o'tgan / Bepul. */
function PlanChip({ store }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;
  const colors = {
    premium: c.accent,
    trial: c.info,
    expired: c.danger,
    free: c.textMuted,
  };
  const color = colors[store.plan_status] || c.textMuted;
  let label = t(`stores.plan.${store.plan_status}`);
  if ((store.plan_status === 'premium' || store.plan_status === 'trial') && store.days_left !== null) {
    label += ` · ${t('stores.daysLeft', { count: store.days_left })}`;
  }
  return (
    <Chip
      size="small"
      label={label}
      sx={{ bgcolor: `${color}1F`, color, border: `1px solid ${color}44`, fontWeight: 600 }}
    />
  );
}

/** Tanlangan turning kategoriyalari va birliklari — oldindan ko'rish. */
function TypePreview({ type, label, showCategories = true }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;
  if (!type) return null;

  return (
    <Paper sx={{ p: 1.75, borderRadius: '12px', bgcolor: c.surfaceAlt, border: `1px solid ${c.border}` }}>
      {showCategories && (
        <>
          <Typography variant="caption" sx={{ display: 'block', fontWeight: 700, mb: 0.75 }}>
            {t('stores.categories')} · {type.categories.length}
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75, mb: 1.5 }}>
            {type.categories.map((cat) => (
              <Chip
                key={cat.name}
                size="small"
                label={cat.name}
                sx={{ bgcolor: `${cat.color}22`, color: c.text, border: `1px solid ${cat.color}55` }}
              />
            ))}
          </Box>
        </>
      )}
      <Typography variant="caption" sx={{ display: 'block', fontWeight: 700, mb: 0.75 }}>
        {t('stores.units')} · {type.units.length}
      </Typography>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75 }}>
        {type.units.map((u) => (
          <Chip key={u.code} size="small" variant="outlined" label={label(u)} />
        ))}
      </Box>
    </Paper>
  );
}

export default function StoresPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const lang = useUiStore((s) => s.lang);

  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');

  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState(EMPTY_CREATE);
  const [editing, setEditing] = useState(null);
  const [edit, setEdit] = useState({});
  const [paying, setPaying] = useState(null);
  const [payment, setPayment] = useState({ months: 1, amount: '', payment_ref: '' });
  const [deleting, setDeleting] = useState(null);
  const [deleteName, setDeleteName] = useState('');

  const { data: types = [], isLoading: typesLoading } = useQuery({
    queryKey: ['store-types'],
    queryFn: adminApi.storeTypes,
    staleTime: Infinity,
  });
  const { data: stores = [], isLoading } = useQuery({
    queryKey: ['admin-stores'],
    queryFn: adminApi.stores,
  });
  const { data: summary } = useQuery({
    queryKey: ['admin-summary'],
    queryFn: adminApi.summary,
  });
  const { data: storePayments = [] } = useQuery({
    queryKey: ['admin-payments', paying?.id],
    queryFn: () => adminApi.payments({ store_id: paying.id }),
    enabled: Boolean(paying),
  });

  const price = summary?.premium_monthly_price || 0;
  const typeByCode = useMemo(() => Object.fromEntries(types.map((tp) => [tp.code, tp])), [types]);
  const typeLabel = (tp) => (tp ? (lang === 'ru' ? tp.label_ru : tp.label_uz) : '');
  const unitLabel = (u) => (lang === 'ru' ? u.label_ru : u.label_uz);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['admin-stores'] });
    queryClient.invalidateQueries({ queryKey: ['admin-summary'] });
    queryClient.invalidateQueries({ queryKey: ['admin-payments'] });
  };

  const onError = (err) => toast.error(errorMessage(err));

  const createMutation = useMutation({
    mutationFn: adminApi.createStore,
    onSuccess: (res) => {
      toast.success(t('stores.created', { name: res.name }));
      setCreating(false);
      invalidate();
    },
    onError,
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }) => adminApi.updateStore(id, data),
    onSuccess: () => {
      toast.success(t('common.success'));
      setEditing(null);
      invalidate();
    },
    onError,
  });

  const payMutation = useMutation({
    mutationFn: ({ id, data }) => adminApi.addPayment(id, data),
    onSuccess: (res) => {
      toast.success(t('stores.paid', { date: formatDate(res.ends_at) }));
      setPaying(null);
      invalidate();
    },
    onError,
  });

  const cancelPayMutation = useMutation({
    mutationFn: adminApi.cancelPayment,
    onSuccess: () => {
      toast.success(t('payments.canceled'));
      invalidate();
      setPaying(null);
    },
    onError,
  });

  const deleteMutation = useMutation({
    mutationFn: ({ id, name }) => adminApi.deleteStore(id, name),
    onSuccess: (res) => {
      toast.success(res.detail);
      setDeleting(null);
      invalidate();
    },
    onError,
  });

  // --- Filtr va qidiruv ---
  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return stores.filter((s) => {
      if (filter === 'active' && !s.is_active) return false;
      if (filter === 'blocked' && s.is_active) return false;
      if (['premium', 'trial', 'expired', 'free'].includes(filter) && s.plan_status !== filter) return false;
      if (!q) return true;
      return [s.name, s.owner_full_name, s.owner_email, s.owner_phone, s.phone, s.address]
        .filter(Boolean)
        .some((v) => v.toLowerCase().includes(q));
    });
  }, [stores, search, filter]);

  const countFor = (f) => {
    if (f === 'all') return stores.length;
    if (f === 'active') return stores.filter((s) => s.is_active).length;
    if (f === 'blocked') return stores.filter((s) => !s.is_active).length;
    return stores.filter((s) => s.plan_status === f).length;
  };

  // --- Oynalarni ochish ---
  const setField = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setForm((f) => ({ ...f, [field]: value }));
  };

  const openCreate = () => {
    setForm(EMPTY_CREATE);
    setCreating(true);
  };

  const openEdit = (store) => {
    setEdit({
      name: store.name,
      phone: store.phone || '',
      address: store.address || '',
      store_type: store.store_type,
      is_active: store.is_active,
      owner_password: '',
    });
    setEditing(store);
  };

  const openPay = (store) => {
    setPayment({ months: 1, amount: String(price), payment_ref: '' });
    setPaying(store);
  };

  const openDelete = (store) => {
    setDeleteName('');
    setDeleting(store);
  };

  const submitCreate = () => {
    const text = (v) => v.trim() || null;
    createMutation.mutate({
      name: form.name.trim(),
      store_type: form.store_type,
      phone: text(form.phone),
      address: text(form.address),
      with_categories: form.with_categories,
      trial_days: Number(form.trial_days) || 0,
      owner_full_name: form.owner_full_name.trim(),
      owner_email: form.owner_email.trim(),
      owner_password: form.owner_password,
      owner_phone: text(form.owner_phone),
    });
  };

  const submitEdit = () => {
    const data = {
      name: edit.name.trim(),
      phone: edit.phone.trim() || null,
      address: edit.address.trim() || null,
      store_type: edit.store_type,
      is_active: edit.is_active,
    };
    if (edit.owner_password) data.owner_password = edit.owner_password;
    updateMutation.mutate({ id: editing.id, data });
  };

  // To'lov qaysi kundan boshlanadi: joriy muddat hali tugamagan bo'lsa —
  // o'sha kundan, aks holda bugundan (backend ham shunday hisoblaydi).
  const payStart = (() => {
    if (!paying) return todayIso();
    const exp = paying.plan_expires_at;
    const today = todayIso();
    return exp && exp >= today && ['trial', 'premium'].includes(paying.plan) ? exp : today;
  })();
  const payEnd = addMonths(payStart, payment.months);

  if (isLoading || typesLoading) return <LoadingScreen />;

  const canCreate =
    form.store_type &&
    form.name.trim().length >= 2 &&
    form.owner_full_name.trim().length >= 2 &&
    form.owner_email.includes('@') &&
    form.owner_password.length >= 6;

  return (
    <Box>
      <PageHeader
        title={t('nav.stores')}
        subtitle={t('stores.subtitle', { count: stores.length })}
        actions={
          <Button variant="contained" startIcon={<AddRounded />} onClick={openCreate}>
            {t('stores.add')}
          </Button>
        }
      />

      {/* --- Raqamlar --- */}
      {summary && (
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: { xs: 'repeat(2, 1fr)', md: 'repeat(5, 1fr)' },
            gap: 1.5,
            mb: 2.5,
          }}
        >
          <StatCard compact label={t('stores.stat.total')} value={summary.stores_total}
            icon={<StorefrontOutlined />} color={c.info}
            onClick={() => setFilter('all')} />
          <StatCard compact label={t('stores.stat.premium')} value={summary.premium}
            icon={<WorkspacePremiumOutlined />} color={c.accent}
            onClick={() => setFilter('premium')} />
          <StatCard compact label={t('stores.stat.trial')} value={summary.trial}
            icon={<HourglassBottomOutlined />} color={c.warn}
            onClick={() => setFilter('trial')} />
          <StatCard compact label={t('stores.stat.expired')} value={summary.expired + summary.free}
            icon={<ErrorOutlineRounded />} color={c.danger}
            onClick={() => setFilter('expired')} />
          <StatCard compact label={t('stores.stat.revenueMonth')} value={money(summary.revenue_month)}
            icon={<TrendingUpRounded />} color={c.accent} />
        </Box>
      )}

      {/* --- Qidiruv va filtr --- */}
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center', mb: 2 }}>
        <TextField
          size="small"
          placeholder={t('stores.search')}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          sx={{ minWidth: 260, flexGrow: { xs: 1, md: 0 } }}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start"><SearchRounded fontSize="small" /></InputAdornment>
            ),
          }}
        />
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75 }}>
          {FILTERS.map((f) => (
            <Chip
              key={f}
              label={`${t(`stores.filter.${f}`)} · ${countFor(f)}`}
              onClick={() => setFilter(f)}
              color={filter === f ? 'primary' : 'default'}
              variant={filter === f ? 'filled' : 'outlined'}
            />
          ))}
        </Box>
      </Box>

      {stores.length === 0 ? (
        <EmptyState
          title={t('stores.empty')}
          hint={t('stores.emptyHint')}
          action={
            <Button variant="contained" startIcon={<AddRounded />} onClick={openCreate}>
              {t('stores.add')}
            </Button>
          }
        />
      ) : visible.length === 0 ? (
        <Typography color="text.secondary" sx={{ py: 5, textAlign: 'center' }}>
          {t('stores.notFound')}
        </Typography>
      ) : (
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 1.5 }}>
          {visible.map((s) => {
            const tp = typeByCode[s.store_type];
            const color = tp?.color || c.accent;
            return (
              <Paper
                key={s.id}
                sx={{
                  p: 2, borderRadius: '14px', bgcolor: c.surface,
                  border: `1px solid ${s.is_active ? c.border : `${c.danger}55`}`,
                  display: 'flex', flexDirection: 'column',
                }}
              >
                <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'flex-start', mb: 1.25 }}>
                  <Box
                    sx={{
                      width: 42, height: 42, borderRadius: '12px', flexShrink: 0,
                      display: 'grid', placeItems: 'center', bgcolor: `${color}22`, color,
                    }}
                  >
                    <TypeIcon type={tp} />
                  </Box>
                  <Box sx={{ minWidth: 0, flexGrow: 1 }}>
                    <Typography sx={{ fontWeight: 600 }} noWrap>{s.name}</Typography>
                    <Typography variant="caption" noWrap sx={{ display: 'block' }}>
                      {typeLabel(tp) || s.store_type_label}
                    </Typography>
                  </Box>
                  {!s.is_active && (
                    <Chip size="small" label={t('stores.blocked')} sx={{ bgcolor: `${c.danger}1F`, color: c.danger }} />
                  )}
                </Box>

                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', mb: 1.25 }}>
                  <PlanChip store={s} />
                  {s.plan_expires_at && (
                    <Typography variant="caption">
                      {t('stores.until', { date: formatDate(s.plan_expires_at) })}
                    </Typography>
                  )}
                </Box>

                <Typography variant="body2" noWrap>{s.owner_full_name || '—'}</Typography>
                <Typography variant="caption" noWrap sx={{ display: 'block' }}>
                  {[s.owner_email, s.owner_phone || s.phone].filter(Boolean).join(' · ') || '—'}
                </Typography>

                <Box sx={{ display: 'flex', gap: 2, mt: 1.25, mb: 1.5, flexWrap: 'wrap' }}>
                  <Typography variant="caption">{t('nav.products')}: <b>{s.product_count}</b></Typography>
                  <Typography variant="caption">{t('nav.team')}: <b>{s.worker_count}</b></Typography>
                  <Typography variant="caption">
                    {t('stores.paidTotal')}: <b>{money(s.paid_total)}</b>
                  </Typography>
                </Box>

                <Box sx={{ display: 'flex', gap: 0.5, mt: 'auto', alignItems: 'center' }}>
                  <Button
                    size="small" variant="contained" startIcon={<PaymentsOutlined />}
                    onClick={() => openPay(s)} sx={{ flexGrow: 1 }}
                  >
                    {t('stores.markPaid')}
                  </Button>
                  <Tooltip title={t('common.edit')}>
                    <IconButton size="small" onClick={() => openEdit(s)}>
                      <EditOutlined fontSize="small" />
                    </IconButton>
                  </Tooltip>
                  <Tooltip title={s.is_active ? t('stores.block') : t('stores.unblock')}>
                    <IconButton
                      size="small"
                      disabled={updateMutation.isPending}
                      sx={{ color: s.is_active ? c.warn : c.accent }}
                      onClick={() => updateMutation.mutate({ id: s.id, data: { is_active: !s.is_active } })}
                    >
                      {s.is_active ? <BlockOutlined fontSize="small" /> : <CheckCircleOutline fontSize="small" />}
                    </IconButton>
                  </Tooltip>
                  <Tooltip title={t('common.delete')}>
                    <IconButton size="small" sx={{ color: c.danger }} onClick={() => openDelete(s)}>
                      <DeleteOutlineRounded fontSize="small" />
                    </IconButton>
                  </Tooltip>
                </Box>
              </Paper>
            );
          })}
        </Box>
      )}

      {/* --- Yangi do'kon --- */}
      <Dialog open={creating} onClose={() => setCreating(false)} maxWidth="md" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{t('stores.add')}</DialogTitle>
        <DialogContent>
          <Typography variant="caption" sx={{ display: 'block', fontWeight: 700, mb: 1 }}>
            1. {t('stores.chooseType')}
          </Typography>
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: 'repeat(2, 1fr)', sm: 'repeat(3, 1fr)', md: 'repeat(5, 1fr)' },
              gap: 1,
              mb: 2,
            }}
          >
            {types.map((tp) => {
              const active = form.store_type === tp.code;
              const choose = () => setForm((f) => ({ ...f, store_type: tp.code }));
              return (
                <Paper
                  key={tp.code}
                  role="button"
                  tabIndex={0}
                  onClick={choose}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      choose();
                    }
                  }}
                  sx={{
                    p: 1.25,
                    borderRadius: '12px',
                    cursor: 'pointer',
                    textAlign: 'center',
                    bgcolor: active ? `${tp.color}1F` : c.surfaceAlt,
                    border: `1.5px solid ${active ? tp.color : c.border}`,
                    transition: 'border-color .15s, background-color .15s',
                    '&:hover': { borderColor: tp.color },
                  }}
                >
                  <Box sx={{ color: tp.color, mb: 0.5 }}>
                    <TypeIcon type={tp} size={26} />
                  </Box>
                  <Typography variant="body2" sx={{ fontWeight: active ? 700 : 500, lineHeight: 1.25 }}>
                    {typeLabel(tp)}
                  </Typography>
                </Paper>
              );
            })}
          </Box>

          {form.store_type ? (
            <Box sx={{ mb: 2 }}>
              <TypePreview
                type={typeByCode[form.store_type]}
                label={unitLabel}
                showCategories={form.with_categories}
              />
              <FormControlLabel
                sx={{ mt: 0.5 }}
                control={<Switch checked={form.with_categories} onChange={setField('with_categories')} />}
                label={<Typography variant="body2">{t('stores.withCategories')}</Typography>}
              />
            </Box>
          ) : (
            <Alert severity="info" sx={{ mb: 2, borderRadius: '12px' }}>{t('stores.chooseTypeHint')}</Alert>
          )}

          <Divider sx={{ borderColor: c.border, mb: 2 }}>
            <Typography variant="caption">2. {t('stores.storeInfo')}</Typography>
          </Divider>
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2, mb: 2 }}>
            <TextField label={t('stores.name')} value={form.name} onChange={setField('name')} required fullWidth />
            <TextField label={t('stores.phone')} value={form.phone} onChange={setField('phone')} fullWidth />
            <TextField label={t('stores.address')} value={form.address} onChange={setField('address')} fullWidth />
            <TextField
              label={t('stores.trialDays')} type="number" value={form.trial_days}
              onChange={setField('trial_days')} fullWidth
              inputProps={{ min: 0, max: 365 }}
              helperText={t('stores.trialDaysHint')}
            />
          </Box>

          <Divider sx={{ borderColor: c.border, mb: 2 }}>
            <Typography variant="caption">3. {t('stores.ownerInfo')}</Typography>
          </Divider>
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
            <TextField
              label={t('auth.fullName')} value={form.owner_full_name}
              onChange={setField('owner_full_name')} required fullWidth
            />
            <TextField
              label={t('stores.phone')} value={form.owner_phone}
              onChange={setField('owner_phone')} fullWidth
            />
            <TextField
              label={t('auth.email')} type="email" value={form.owner_email}
              onChange={setField('owner_email')} required fullWidth autoComplete="off"
            />
            <TextField
              label={t('stores.password')} type="text" value={form.owner_password}
              onChange={setField('owner_password')} required fullWidth autoComplete="new-password"
              helperText={t('stores.passwordHint')}
            />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setCreating(false)} color="inherit">{t('common.cancel')}</Button>
          <Button variant="contained" disabled={!canCreate || createMutation.isPending} onClick={submitCreate}>
            {createMutation.isPending ? t('common.loading') : t('stores.create')}
          </Button>
        </DialogActions>
      </Dialog>

      {/* --- Tahrirlash --- */}
      <Dialog open={Boolean(editing)} onClose={() => setEditing(null)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>{editing?.name}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gap: 2, pt: 0.5 }}>
            <TextField
              label={t('stores.name')} value={edit.name || ''}
              onChange={(e) => setEdit((v) => ({ ...v, name: e.target.value }))} fullWidth
            />
            <TextField
              select label={t('stores.type')} value={edit.store_type || ''}
              onChange={(e) => setEdit((v) => ({ ...v, store_type: e.target.value }))} fullWidth
              helperText={editing && edit.store_type !== editing.store_type ? t('stores.typeChangeHint') : ' '}
            >
              {types.map((tp) => (
                <MenuItem key={tp.code} value={tp.code}>{typeLabel(tp)}</MenuItem>
              ))}
            </TextField>
            <TypePreview type={typeByCode[edit.store_type]} label={unitLabel} showCategories={false} />
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
              <TextField
                label={t('stores.phone')} value={edit.phone || ''}
                onChange={(e) => setEdit((v) => ({ ...v, phone: e.target.value }))} fullWidth
              />
              <TextField
                label={t('stores.address')} value={edit.address || ''}
                onChange={(e) => setEdit((v) => ({ ...v, address: e.target.value }))} fullWidth
              />
            </Box>
            <TextField
              label={t('stores.newOwnerPassword')} value={edit.owner_password || ''}
              onChange={(e) => setEdit((v) => ({ ...v, owner_password: e.target.value }))}
              fullWidth autoComplete="new-password"
              error={Boolean(edit.owner_password) && edit.owner_password.length < 6}
              helperText={t('stores.newOwnerPasswordHint', { email: editing?.owner_email || '' })}
            />
            <FormControlLabel
              control={
                <Switch
                  checked={Boolean(edit.is_active)}
                  onChange={(e) => setEdit((v) => ({ ...v, is_active: e.target.checked }))}
                />
              }
              label={t('stores.active')}
            />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setEditing(null)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained"
            disabled={
              updateMutation.isPending ||
              (edit.name || '').trim().length < 2 ||
              (Boolean(edit.owner_password) && edit.owner_password.length < 6)
            }
            onClick={submitEdit}
          >
            {t('common.save')}
          </Button>
        </DialogActions>
      </Dialog>

      {/* --- To'lov --- */}
      <Dialog open={Boolean(paying)} onClose={() => setPaying(null)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>
          {t('stores.markPaid')} · {paying?.name}
        </DialogTitle>
        <DialogContent>
          {paying && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2, flexWrap: 'wrap' }}>
              <Typography variant="body2">{t('stores.currentPlan')}:</Typography>
              <PlanChip store={paying} />
            </Box>
          )}

          <Typography variant="caption" sx={{ display: 'block', fontWeight: 700, mb: 1 }}>
            {t('stores.months')}
          </Typography>
          <Box sx={{ display: 'flex', gap: 1, mb: 2, flexWrap: 'wrap' }}>
            {MONTH_OPTIONS.map((m) => (
              <Chip
                key={m}
                label={t('stores.monthsCount', { count: m })}
                color={payment.months === m ? 'primary' : 'default'}
                variant={payment.months === m ? 'filled' : 'outlined'}
                onClick={() => setPayment((p) => ({ ...p, months: m, amount: String(price * m) }))}
              />
            ))}
          </Box>

          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2, mb: 2 }}>
            <TextField
              label={t('stores.amount')} type="number" value={payment.amount}
              onChange={(e) => setPayment((p) => ({ ...p, amount: e.target.value }))}
              fullWidth inputProps={{ min: 0, step: 'any' }}
              helperText={t('stores.pricePerMonth', { price: money(price) })}
            />
            <TextField
              label={t('stores.paymentRef')} value={payment.payment_ref}
              onChange={(e) => setPayment((p) => ({ ...p, payment_ref: e.target.value }))}
              fullWidth placeholder={t('stores.paymentRefPlaceholder')}
            />
          </Box>

          <Alert severity="success" icon={<WorkspacePremiumOutlined />} sx={{ borderRadius: '12px', mb: 2 }}>
            {t('stores.paymentPeriod', { from: formatDate(payStart), to: formatDate(payEnd) })}
          </Alert>

          {storePayments.length > 0 && (
            <>
              <Divider sx={{ borderColor: c.border, mb: 1 }}>
                <Typography variant="caption">{t('stores.paymentHistory')}</Typography>
              </Divider>
              {storePayments.map((p) => (
                <Box
                  key={p.id}
                  sx={{
                    display: 'flex', alignItems: 'center', gap: 1, py: 1,
                    borderBottom: `1px solid ${c.border}`,
                    opacity: p.status === 'canceled' ? 0.5 : 1,
                  }}
                >
                  <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                    <Typography variant="body2" sx={{ fontWeight: 600 }} className="num">
                      {money(p.amount)} · {t('stores.monthsCount', { count: p.months })}
                    </Typography>
                    <Typography variant="caption">
                      {formatDate(p.starts_at)} — {formatDate(p.ends_at)}
                      {p.payment_ref ? ` · ${p.payment_ref}` : ''}
                      {p.status === 'canceled' ? ` · ${t('payments.status.canceled')}` : ''}
                    </Typography>
                  </Box>
                  {p.status === 'paid' && (
                    <Tooltip title={t('payments.cancel')}>
                      <IconButton
                        size="small" sx={{ color: c.danger }}
                        disabled={cancelPayMutation.isPending}
                        onClick={() => cancelPayMutation.mutate(p.id)}
                      >
                        <UndoRounded fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  )}
                </Box>
              ))}
            </>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setPaying(null)} color="inherit">{t('common.cancel')}</Button>
          <Button
            variant="contained"
            startIcon={<PaymentsOutlined />}
            disabled={payMutation.isPending || payment.amount === '' || Number(payment.amount) < 0}
            onClick={() =>
              payMutation.mutate({
                id: paying.id,
                data: {
                  months: payment.months,
                  amount: Number(payment.amount),
                  payment_ref: payment.payment_ref.trim() || null,
                },
              })
            }
          >
            {t('stores.confirmPayment')}
          </Button>
        </DialogActions>
      </Dialog>

      {/* --- O'chirish --- */}
      <Dialog open={Boolean(deleting)} onClose={() => setDeleting(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700, color: c.danger }}>{t('stores.deleteTitle')}</DialogTitle>
        <DialogContent>
          <Alert severity="error" sx={{ borderRadius: '12px', mb: 2 }}>
            {t('stores.deleteWarning', { name: deleting?.name })}
          </Alert>
          <Typography variant="body2" sx={{ mb: 1 }}>
            {t('stores.deleteConfirmHint')} <b>{deleting?.name}</b>
          </Typography>
          <TextField
            value={deleteName}
            onChange={(e) => setDeleteName(e.target.value)}
            fullWidth autoFocus placeholder={deleting?.name}
          />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button onClick={() => setDeleting(null)} color="inherit">{t('common.cancel')}</Button>
          {deleting?.is_active && (
            <Button
              color="warning"
              onClick={() => {
                updateMutation.mutate({ id: deleting.id, data: { is_active: false } });
                setDeleting(null);
              }}
            >
              {t('stores.blockInstead')}
            </Button>
          )}
          <Button
            variant="contained" color="error"
            disabled={deleteName.trim() !== (deleting?.name || '').trim() || deleteMutation.isPending}
            onClick={() => deleteMutation.mutate({ id: deleting.id, name: deleteName.trim() })}
          >
            {t('common.delete')}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
