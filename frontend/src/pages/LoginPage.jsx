/**
 * Kirish, ro'yxatdan o'tish va parolni tiklash — bitta ekranda.
 *
 * Bosqichlar `mode` bilan almashinadi, alohida marshrutlarsiz: bu bitta
 * dialog oqimi, va "orqaga" tugmasi brauzer tarixiga aralashmasligi
 * kerak — foydalanuvchi kod kiritish bosqichidan orqaga bosganda
 * saytdan chiqib ketmasin.
 */
import { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Collapse,
  Divider,
  Link,
  Paper,
  Tab,
  Tabs,
  TextField,
  Typography,
  useTheme,
} from '@mui/material';
import { TranslateRounded } from '@mui/icons-material';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import { authApi, deviceUid, errorMessage } from '../api';
import useAuthStore from '../store/authStore';
import useUiStore from '../store/uiStore';

const MODES = {
  LOGIN: 'login',
  REGISTER: 'register',
  VERIFY: 'verify',
  RESET_REQUEST: 'resetRequest',
  RESET_CODE: 'resetCode',
  RESET_PASSWORD: 'resetPassword',
};

/** Kalitni kiritish paytida formatlaydi: OX-XXXX-XXXX-XXXX-XXXX. */
function formatKey(raw) {
  const clean = raw.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 18);
  if (!clean) return '';
  let out = clean.slice(0, 2);
  for (let i = 2; i < clean.length; i += 4) {
    out += `-${clean.slice(i, i + 4)}`;
  }
  return out;
}

export default function LoginPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const navigate = useNavigate();
  const c = theme.palette.custom;

  const signIn = useAuthStore((s) => s.signIn);
  const lang = useUiStore((s) => s.lang);
  const setLang = useUiStore((s) => s.setLang);

  const [mode, setMode] = useState(MODES.LOGIN);
  const [tab, setTab] = useState(0); // 0 — ega, 1 — xodim
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [resendIn, setResendIn] = useState(0);
  const [showRef, setShowRef] = useState(false);

  const [form, setForm] = useState({
    email: '',
    password: '',
    accessKey: '',
    fullName: '',
    storeName: '',
    phone: '',
    referral: '',
    code: '',
    newPassword: '',
    repeatPassword: '',
    resetToken: '',
  });

  const set = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));

  // Kodni qayta yuborish uchun sanoq.
  useEffect(() => {
    if (resendIn <= 0) return undefined;
    const timer = setTimeout(() => setResendIn((n) => n - 1), 1000);
    return () => clearTimeout(timer);
  }, [resendIn]);

  const go = (next) => {
    setMode(next);
    setError('');
    setInfo('');
  };

  const run = async (action) => {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  // --- Amallar ---
  const doLogin = () =>
    run(async () => {
      const payload =
        tab === 0
          ? { email: form.email.trim(), password: form.password, device_uid: deviceUid() }
          : { access_key: form.accessKey, device_uid: deviceUid() };

      const { access_token: token } = tab === 0
        ? await authApi.login(payload)
        : await authApi.loginKey(payload);

      await signIn(token);
      navigate('/', { replace: true });
    });

  const doRegister = () =>
    run(async () => {
      const res = await authApi.register({
        full_name: form.fullName.trim(),
        store_name: form.storeName.trim(),
        email: form.email.trim(),
        password: form.password,
        phone: form.phone.trim() || null,
        referral_code: form.referral.trim() || null,
      });
      setResendIn(res.resend_after || 60);
      setInfo(res.detail);
      go(MODES.VERIFY);
      setInfo(res.detail);
    });

  const doVerify = () =>
    run(async () => {
      const { access_token: token } = await authApi.verifyEmail({
        email: form.email.trim(),
        code: form.code.trim(),
      });
      await signIn(token);
      navigate('/', { replace: true });
    });

  const doResendCode = (purpose) =>
    run(async () => {
      const res = await authApi.resendCode({ email: form.email.trim(), purpose });
      setResendIn(res.resend_after || 60);
      setInfo(res.detail);
    });

  const doRequestReset = () =>
    run(async () => {
      const res = await authApi.requestReset({ email: form.email.trim() });
      setResendIn(res.resend_after || 60);
      go(MODES.RESET_CODE);
      setInfo(res.detail);
    });

  const doVerifyReset = () =>
    run(async () => {
      const { reset_token: token } = await authApi.verifyReset({
        email: form.email.trim(),
        code: form.code.trim(),
      });
      setForm((f) => ({ ...f, resetToken: token }));
      go(MODES.RESET_PASSWORD);
    });

  const doSetPassword = () =>
    run(async () => {
      if (form.newPassword !== form.repeatPassword) {
        throw new Error(t('auth.passwordsDiffer'));
      }
      const res = await authApi.confirmReset({
        reset_token: form.resetToken,
        new_password: form.newPassword,
      });
      go(MODES.LOGIN);
      setInfo(res.detail);
    });

  // --- Ko'rinish ---
  const card = (children, { title, subtitle, onSubmit }) => (
    <Paper
      component="form"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
      sx={{ p: { xs: 2.5, md: 3.5 }, borderRadius: '20px', bgcolor: c.surface }}
    >
      <Box sx={{ mb: 2.5 }}>
        <Typography variant="h2">{title}</Typography>
        {subtitle && (
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            {subtitle}
          </Typography>
        )}
      </Box>

      <Collapse in={Boolean(error)}>
        <Alert severity="error" sx={{ mb: 2, borderRadius: '12px' }} onClose={() => setError('')}>
          {error}
        </Alert>
      </Collapse>
      <Collapse in={Boolean(info) && !error}>
        <Alert severity="success" sx={{ mb: 2, borderRadius: '12px' }} onClose={() => setInfo('')}>
          {info}
        </Alert>
      </Collapse>

      {children}
    </Paper>
  );

  const submitButton = (label) => (
    <Button type="submit" variant="contained" size="large" fullWidth disabled={busy} sx={{ mt: 2.5 }}>
      {busy ? t('common.loading') : label}
    </Button>
  );

  return (
    <Box>
      {/* Til tanlovi kirishdan OLDIN: rus tilida o'qimaydigan odam
          o'zbekcha kirish ekranini ko'rishi kerak. */}
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 1.5 }}>
        <Button
          size="small"
          startIcon={<TranslateRounded />}
          onClick={() => setLang(lang === 'uz' ? 'ru' : 'uz')}
          sx={{ color: c.textMuted }}
        >
          {lang === 'uz' ? "O'zbekcha" : 'Русский'}
        </Button>
      </Box>

      {mode === MODES.LOGIN &&
        card(
          <>
            <Tabs
              value={tab}
              onChange={(_, v) => { setTab(v); setError(''); }}
              variant="fullWidth"
              sx={{
                mb: 2.5,
                minHeight: 44,
                bgcolor: c.surfaceAlt,
                borderRadius: '12px',
                p: 0.5,
                '& .MuiTabs-indicator': { display: 'none' },
                '& .Mui-selected': { bgcolor: `${c.accent}22`, borderRadius: '9px', color: `${c.accent} !important` },
              }}
            >
              <Tab label={t('auth.owner')} sx={{ minHeight: 38, borderRadius: '9px' }} />
              <Tab label={t('auth.worker')} sx={{ minHeight: 38, borderRadius: '9px' }} />
            </Tabs>

            {tab === 0 ? (
              <Box sx={{ display: 'grid', gap: 2 }}>
                <TextField
                  label={t('auth.email')}
                  type="email"
                  value={form.email}
                  onChange={set('email')}
                  autoComplete="username"
                  fullWidth
                  autoFocus
                />
                <TextField
                  label={t('auth.password')}
                  type="password"
                  value={form.password}
                  onChange={set('password')}
                  autoComplete="current-password"
                  fullWidth
                />
              </Box>
            ) : (
              <Box sx={{ display: 'grid', gap: 1 }}>
                <TextField
                  label={t('auth.accessKey')}
                  value={form.accessKey}
                  onChange={(e) => setForm((f) => ({ ...f, accessKey: formatKey(e.target.value) }))}
                  placeholder="OX-XXXX-XXXX-XXXX-XXXX"
                  autoComplete="off"
                  spellCheck={false}
                  fullWidth
                  autoFocus
                  inputProps={{ style: { letterSpacing: '0.08em', fontFamily: 'monospace' } }}
                />
                <Typography variant="caption" color="text.secondary">
                  {t('auth.keyHint')}
                </Typography>
              </Box>
            )}

            {submitButton(t('auth.login'))}

            {tab === 0 && (
              <>
                <Divider sx={{ my: 2.5, borderColor: c.border }} />
                <Box sx={{ display: 'flex', justifyContent: 'space-between', gap: 1 }}>
                  <Link component="button" type="button" underline="hover" onClick={() => go(MODES.REGISTER)}>
                    {t('auth.register')}
                  </Link>
                  <Link component="button" type="button" underline="hover" onClick={() => go(MODES.RESET_REQUEST)}>
                    {t('auth.forgotPassword')}
                  </Link>
                </Box>
              </>
            )}
          </>,
          { title: t('auth.login'), subtitle: t('app.tagline'), onSubmit: doLogin },
        )}

      {mode === MODES.REGISTER &&
        card(
          <>
            <Box sx={{ display: 'grid', gap: 2 }}>
              <TextField label={t('auth.fullName')} value={form.fullName} onChange={set('fullName')} fullWidth autoFocus />
              <TextField label={t('auth.storeName')} value={form.storeName} onChange={set('storeName')} fullWidth />
              <TextField label={t('auth.phone')} value={form.phone} onChange={set('phone')} type="tel" fullWidth />
              <TextField label={t('auth.email')} value={form.email} onChange={set('email')} type="email" fullWidth />
              <TextField label={t('auth.passwordMin')} value={form.password} onChange={set('password')} type="password" fullWidth />

              {/* Hamkor kodi havola ostida: u ozchilikka kerak, formadagi
                  ortiqcha maydon esa qolganini cho'chitadi. */}
              {showRef ? (
                <TextField label={t('auth.referralCode')} value={form.referral} onChange={set('referral')} fullWidth />
              ) : (
                <Link component="button" type="button" underline="hover" onClick={() => setShowRef(true)} sx={{ justifySelf: 'start' }}>
                  {t('auth.referral')}
                </Link>
              )}
            </Box>

            {submitButton(t('auth.signUp'))}

            <Box sx={{ mt: 2, textAlign: 'center' }}>
              <Link component="button" type="button" underline="hover" onClick={() => go(MODES.LOGIN)}>
                {t('auth.haveAccount')}
              </Link>
            </Box>
          </>,
          { title: t('auth.register'), subtitle: t('app.tagline'), onSubmit: doRegister },
        )}

      {(mode === MODES.VERIFY || mode === MODES.RESET_CODE) &&
        card(
          <>
            <TextField
              label={t('auth.code')}
              value={form.code}
              onChange={(e) => setForm((f) => ({ ...f, code: e.target.value.replace(/\D/g, '').slice(0, 6) }))}
              placeholder="––––––"
              autoComplete="one-time-code"
              inputProps={{
                inputMode: 'numeric',
                style: { textAlign: 'center', fontSize: 26, letterSpacing: '0.5em', fontFamily: 'monospace' },
              }}
              fullWidth
              autoFocus
            />

            {submitButton(t('auth.confirm'))}

            <Box sx={{ mt: 2, display: 'flex', justifyContent: 'space-between', gap: 1 }}>
              <Link
                component="button"
                type="button"
                underline="hover"
                disabled={resendIn > 0}
                onClick={() => doResendCode(mode === MODES.VERIFY ? 'verify' : 'reset')}
                sx={{ opacity: resendIn > 0 ? 0.5 : 1, pointerEvents: resendIn > 0 ? 'none' : 'auto' }}
              >
                {resendIn > 0 ? t('auth.resendIn', { count: resendIn }) : t('auth.resend')}
              </Link>
              <Link component="button" type="button" underline="hover" onClick={() => go(MODES.LOGIN)}>
                {t('auth.back')}
              </Link>
            </Box>
          </>,
          {
            title: t('auth.codeTitle'),
            subtitle: `${t('auth.codeSub')} · ${form.email}`,
            onSubmit: mode === MODES.VERIFY ? doVerify : doVerifyReset,
          },
        )}

      {mode === MODES.RESET_REQUEST &&
        card(
          <>
            <TextField label={t('auth.email')} value={form.email} onChange={set('email')} type="email" fullWidth autoFocus />
            {submitButton(t('auth.getCode'))}
            <Box sx={{ mt: 2, textAlign: 'center' }}>
              <Link component="button" type="button" underline="hover" onClick={() => go(MODES.LOGIN)}>
                {t('auth.backToLogin')}
              </Link>
            </Box>
          </>,
          { title: t('auth.resetTitle'), subtitle: t('auth.resetSub'), onSubmit: doRequestReset },
        )}

      {mode === MODES.RESET_PASSWORD &&
        card(
          <>
            <Box sx={{ display: 'grid', gap: 2 }}>
              <TextField label={t('auth.newPassword')} value={form.newPassword} onChange={set('newPassword')} type="password" fullWidth autoFocus />
              <TextField label={t('auth.repeatPassword')} value={form.repeatPassword} onChange={set('repeatPassword')} type="password" fullWidth />
            </Box>
            {submitButton(t('auth.savePassword'))}
          </>,
          { title: t('auth.newPassword'), subtitle: t('auth.newPasswordSub'), onSubmit: doSetPassword },
        )}
    </Box>
  );
}
