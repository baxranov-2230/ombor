/**
 * Sozlamalar.
 *
 * Uch bo'lim: do'kon, profil, ko'rinish. Har biri alohida saqlanadi —
 * bitta katta "Saqlash" tugmasi bo'lsa, faqat mavzuni almashtirmoqchi
 * bo'lgan odam ham butun formani yuborishga majbur bo'lardi.
 */
import { useEffect, useState } from 'react';
import {
  Box, Button, Chip, Divider, FormControlLabel, Grid, MenuItem, Paper,
  Switch, Tab, Tabs, TextField, Typography, useTheme,
} from '@mui/material';
import { DarkModeOutlined, LightModeOutlined, NightsStayOutlined } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import { authApi, errorMessage, settingsApi } from '../api';
import useAuthStore from '../store/authStore';
import useUiStore from '../store/uiStore';

const CURRENCIES = ['UZS', 'RUB', 'KZT', 'KGS', 'TJS', 'USD'];
const THEME_OPTIONS = [
  { key: 'dark', icon: <DarkModeOutlined fontSize="small" />, labelKey: 'settings.themeDark' },
  { key: 'light', icon: <LightModeOutlined fontSize="small" />, labelKey: 'settings.themeLight' },
  { key: 'midnight', icon: <NightsStayOutlined fontSize="small" />, labelKey: 'settings.themeMidnight' },
];

export default function SettingsPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const user = useAuthStore((s) => s.user);
  const patchStore = useAuthStore((s) => s.patchStore);
  const patchUser = useAuthStore((s) => s.patchUser);
  const themeName = useUiStore((s) => s.theme);
  const setTheme = useUiStore((s) => s.setTheme);
  const lang = useUiStore((s) => s.lang);
  const setLang = useUiStore((s) => s.setLang);

  // Admin xizmat do'konining sozlamalarini ko'rmaydi — faqat profil va
  // ko'rinish.
  const isAdmin = Boolean(user?.is_superadmin);
  const [tab, setTab] = useState(isAdmin ? 1 : 0);
  const [storeForm, setStoreForm] = useState(null);
  const [profileForm, setProfileForm] = useState({ full_name: '', phone: '' });
  const [passwords, setPasswords] = useState({ current: '', next: '' });

  const { data: store, isLoading } = useQuery({
    queryKey: ['settings', 'store'],
    queryFn: settingsApi.getStore,
  });

  useEffect(() => {
    if (store) setStoreForm(store);
  }, [store]);

  useEffect(() => {
    if (user) setProfileForm({ full_name: user.full_name, phone: user.phone || '' });
  }, [user]);

  const storeMutation = useMutation({
    mutationFn: (payload) => settingsApi.updateStore(payload),
    onSuccess: (updated) => {
      toast.success(t('common.success'));
      patchStore(updated);
      queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const profileMutation = useMutation({
    mutationFn: (payload) => settingsApi.updateProfile(payload),
    onSuccess: (res) => {
      toast.success(res.detail);
      patchUser(profileForm);
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const passwordMutation = useMutation({
    mutationFn: () => authApi.changePassword({
      current_password: passwords.current,
      new_password: passwords.next,
    }),
    onSuccess: (res) => {
      toast.success(res.detail);
      setPasswords({ current: '', next: '' });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  if (isLoading || !storeForm) return <LoadingScreen />;

  const setStoreField = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setStoreForm((f) => ({ ...f, [field]: value }));
  };

  return (
    <Box>
      <PageHeader title={t('nav.settings')} subtitle={isAdmin ? user?.email : store?.name} />

      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2.5, borderBottom: `1px solid ${c.border}` }}>
        {!isAdmin && <Tab value={0} label={t('settings.store')} />}
        <Tab value={1} label={t('settings.profile')} />
        <Tab value={2} label={t('settings.appearance')} />
      </Tabs>

      {/* --- Do'kon --- */}
      {tab === 0 && (
        <Grid container spacing={2}>
          <Grid item xs={12} md={7}>
            <Paper sx={{ p: 2.5, borderRadius: '16px', bgcolor: c.surface }}>
              <Box sx={{ display: 'grid', gap: 2 }}>
                <TextField label={t('auth.storeName')} value={storeForm.name || ''}
                  onChange={setStoreField('name')} fullWidth />
                <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
                  <TextField label={t('common.phone')} value={storeForm.phone || ''}
                    onChange={setStoreField('phone')} fullWidth />
                  <TextField select label={t('settings.currency')} value={storeForm.currency || 'UZS'}
                    onChange={setStoreField('currency')} fullWidth>
                    {CURRENCIES.map((cur) => <MenuItem key={cur} value={cur}>{cur}</MenuItem>)}
                  </TextField>
                </Box>
                <TextField label={t('common.address')} value={storeForm.address || ''}
                  onChange={setStoreField('address')} fullWidth />

                <Divider sx={{ borderColor: c.border }}>
                  <Typography variant="caption">{t('settings.receipt')}</Typography>
                </Divider>

                <TextField label={t('settings.receiptHeader')} value={storeForm.receipt_header || ''}
                  onChange={setStoreField('receipt_header')} fullWidth multiline rows={2} />
                <TextField label={t('settings.receiptFooter')} value={storeForm.receipt_footer || ''}
                  onChange={setStoreField('receipt_footer')} fullWidth multiline rows={2} />

                <Divider sx={{ borderColor: c.border }}>
                  <Typography variant="caption">{t('nav.groupStock')}</Typography>
                </Divider>

                <FormControlLabel
                  control={<Switch checked={Boolean(storeForm.allow_negative_stock)}
                    onChange={setStoreField('allow_negative_stock')} />}
                  label={t('settings.allowNegative')}
                />
                <TextField label={t('settings.lowStockThreshold')} type="number"
                  value={storeForm.low_stock_threshold ?? ''}
                  onChange={setStoreField('low_stock_threshold')} fullWidth
                  inputProps={{ min: 0, step: 'any' }} />

                <Button variant="contained" disabled={storeMutation.isPending}
                  onClick={() => storeMutation.mutate({
                    name: storeForm.name,
                    phone: storeForm.phone || null,
                    address: storeForm.address || null,
                    receipt_header: storeForm.receipt_header || null,
                    receipt_footer: storeForm.receipt_footer || null,
                    currency: storeForm.currency,
                    allow_negative_stock: storeForm.allow_negative_stock,
                    low_stock_threshold: Number(storeForm.low_stock_threshold) || 0,
                  })}>
                  {t('common.save')}
                </Button>
              </Box>
            </Paper>
          </Grid>

          <Grid item xs={12} md={5}>
            <Paper sx={{ p: 2.5, borderRadius: '16px', bgcolor: c.surface }}>
              <Typography variant="h4" sx={{ mb: 1.5 }}>{t('settings.plan')}</Typography>
              <Chip
                label={store.plan === 'trial' ? 'Sinov muddati' : store.is_premium ? 'Premium' : 'Bepul'}
                sx={{
                  bgcolor: store.is_premium ? `${c.accent}1F` : `${c.border}80`,
                  color: store.is_premium ? c.accent : c.textMuted,
                  fontWeight: 700, mb: 1.5,
                }}
              />
              {store.plan_expires_at && (
                <Typography variant="body2" color="text.secondary">
                  Amal qilish muddati: {store.plan_expires_at}
                </Typography>
              )}
              {store.referral_code && (
                <Box sx={{ mt: 2 }}>
                  <Typography variant="caption" sx={{ display: 'block', mb: 0.5 }}>
                    Sizning hamkor kodingiz
                  </Typography>
                  <Paper sx={{ p: 1.25, borderRadius: '10px', bgcolor: c.surfaceAlt,
                    fontFamily: 'monospace', fontWeight: 700, textAlign: 'center' }}>
                    {store.referral_code}
                  </Paper>
                </Box>
              )}
            </Paper>
          </Grid>
        </Grid>
      )}

      {/* --- Profil --- */}
      {tab === 1 && (
        <Grid container spacing={2}>
          <Grid item xs={12} md={6}>
            <Paper sx={{ p: 2.5, borderRadius: '16px', bgcolor: c.surface }}>
              <Typography variant="h4" sx={{ mb: 2 }}>{t('settings.profile')}</Typography>
              <Box sx={{ display: 'grid', gap: 2 }}>
                <TextField label={t('auth.fullName')} value={profileForm.full_name}
                  onChange={(e) => setProfileForm((f) => ({ ...f, full_name: e.target.value }))} fullWidth />
                <TextField label={t('common.phone')} value={profileForm.phone}
                  onChange={(e) => setProfileForm((f) => ({ ...f, phone: e.target.value }))} fullWidth />
                {user?.email && (
                  <TextField label={t('auth.email')} value={user.email} disabled fullWidth />
                )}
                <Button variant="contained" disabled={profileMutation.isPending}
                  onClick={() => profileMutation.mutate({
                    full_name: profileForm.full_name,
                    phone: profileForm.phone || null,
                  })}>
                  {t('common.save')}
                </Button>
              </Box>
            </Paper>
          </Grid>

          {user?.is_owner && (
            <Grid item xs={12} md={6}>
              <Paper sx={{ p: 2.5, borderRadius: '16px', bgcolor: c.surface }}>
                <Typography variant="h4" sx={{ mb: 2 }}>{t('settings.changePassword')}</Typography>
                <Box sx={{ display: 'grid', gap: 2 }}>
                  <TextField label={t('settings.currentPassword')} type="password"
                    value={passwords.current}
                    onChange={(e) => setPasswords((p) => ({ ...p, current: e.target.value }))} fullWidth />
                  <TextField label={t('auth.newPassword')} type="password"
                    value={passwords.next}
                    onChange={(e) => setPasswords((p) => ({ ...p, next: e.target.value }))} fullWidth />
                  <Button variant="contained"
                    disabled={!passwords.current || passwords.next.length < 6 || passwordMutation.isPending}
                    onClick={() => passwordMutation.mutate()}>
                    {t('common.save')}
                  </Button>
                </Box>
              </Paper>
            </Grid>
          )}
        </Grid>
      )}

      {/* --- Ko'rinish --- */}
      {tab === 2 && (
        <Grid container spacing={2}>
          <Grid item xs={12} md={6}>
            <Paper sx={{ p: 2.5, borderRadius: '16px', bgcolor: c.surface }}>
              <Typography variant="h4" sx={{ mb: 2 }}>{t('settings.theme')}</Typography>
              <Box sx={{ display: 'grid', gap: 1 }}>
                {THEME_OPTIONS.map((option) => (
                  <Button
                    key={option.key}
                    startIcon={option.icon}
                    onClick={() => setTheme(option.key)}
                    sx={{
                      justifyContent: 'flex-start',
                      minHeight: 48,
                      bgcolor: themeName === option.key ? `${c.accent}1A` : c.surfaceAlt,
                      color: themeName === option.key ? c.accent : c.text,
                      border: `1px solid ${themeName === option.key ? `${c.accent}55` : 'transparent'}`,
                    }}
                  >
                    {t(option.labelKey)}
                  </Button>
                ))}
              </Box>

              <Typography variant="h4" sx={{ mt: 3, mb: 2 }}>{t('settings.language')}</Typography>
              <Box sx={{ display: 'flex', gap: 1 }}>
                {['uz', 'ru'].map((code) => (
                  <Button
                    key={code}
                    onClick={() => setLang(code)}
                    sx={{
                      flexGrow: 1, minHeight: 48,
                      bgcolor: lang === code ? `${c.accent}1A` : c.surfaceAlt,
                      color: lang === code ? c.accent : c.text,
                      border: `1px solid ${lang === code ? `${c.accent}55` : 'transparent'}`,
                    }}
                  >
                    {code === 'uz' ? "O'zbekcha" : 'Русский'}
                  </Button>
                ))}
              </Box>
            </Paper>
          </Grid>
        </Grid>
      )}
    </Box>
  );
}
