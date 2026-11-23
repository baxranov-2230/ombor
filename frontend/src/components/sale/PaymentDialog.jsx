/**
 * To'lov oynasi.
 *
 * Ichida o'z numpad'i bor: kassa ko'pincha sensorli ekranda ishlaydi,
 * va tizim klaviaturasi ekranning yarmini yopib qo'yadi. Numpad
 * tugmalari katta — barmoq bilan aniq bosish uchun.
 *
 * Qaytim REAL VAQTDA hisoblanadi: kassir summani terayotganda qancha
 * qaytarish kerakligini darhol ko'rishi kerak, "Hisoblash" tugmasini
 * bosmasdan.
 */
import { useEffect, useMemo, useState } from 'react';
import {
  Box,
  Button,
  Dialog,
  DialogContent,
  IconButton,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import {
  BackspaceOutlined,
  CloseRounded,
  CreditCardOutlined,
  MenuBookOutlined,
  PaymentsOutlined,
  SwapHorizOutlined,
} from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import useAuthStore from '../../store/authStore';
import useCartStore from '../../store/cartStore';
import { money } from '../../utils/format';

// Tez tanlanadigan kupyuralar. Kassirning eng ko'p uchraydigan holati —
// xaridor yumaloq summa beradi, va uni qo'lda terish vaqt oladi.
const QUICK_AMOUNTS = [1000, 5000, 10000, 20000, 50000, 100000];

const TYPES = [
  { key: 'cash', icon: <PaymentsOutlined />, labelKey: 'sale.cash' },
  { key: 'card', icon: <CreditCardOutlined />, labelKey: 'sale.card' },
  { key: 'transfer', icon: <SwapHorizOutlined />, labelKey: 'sale.transfer' },
  { key: 'debt', icon: <MenuBookOutlined />, labelKey: 'sale.debt' },
];

export default function PaymentDialog({ open, initialType, currency, busy, onClose, onSubmit }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('sm'));
  const c = theme.palette.custom;

  const cart = useCartStore();
  const can = useAuthStore((s) => s.can);
  const totals = cart.totals();

  const [type, setType] = useState(initialType || 'cash');
  const [received, setReceived] = useState('');

  // Oyna har ochilganda holat tozalanadi: oldingi savdodan qolgan
  // summa yangi chekka o'tib ketmasligi kerak.
  useEffect(() => {
    if (open) {
      setType(initialType || 'cash');
      setReceived('');
    }
  }, [open, initialType]);

  const availableTypes = useMemo(
    () => TYPES.filter((item) => item.key !== 'debt' || can('can_sell_debt')),
    [can],
  );

  const receivedNum = Number(received) || 0;
  const change = Math.max(0, receivedNum - totals.total);
  const notEnough = type === 'cash' && received !== '' && receivedNum < totals.total;

  const press = (digit) => setReceived((v) => (v === '0' ? String(digit) : v + digit));
  const backspace = () => setReceived((v) => v.slice(0, -1));

  const submit = () => {
    const payload = {
      items: cart.items.map((i) => ({
        product_id: i.product_id,
        qty: Number(i.qty),
        price: Number(i.price),
        discount: Number(i.discount) || 0,
      })),
      payment_type: type,
      client_tx_id: cart.txId,
      customer_id: cart.customerId,
      discount: cart.discount || 0,
      discount_percent: cart.discountPercent || 0,
    };

    if (type === 'cash') {
      // Summa kiritilmagan bo'lsa — "tayyor pul": kassir yumaloq
      // summani sanab olgan va qaytim yo'q.
      payload.cash_received = receivedNum || totals.total;
      payload.paid_cash = totals.total;
    } else if (type === 'card') {
      payload.paid_card = totals.total;
    } else if (type === 'transfer') {
      payload.paid_transfer = totals.total;
    }
    // "debt" da hech narsa to'lanmaydi — hammasi qarz bo'lib qoladi.

    onSubmit(payload);
  };

  const canSubmit =
    !busy &&
    !notEnough &&
    (type !== 'debt' || Boolean(cart.customerId));

  return (
    <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth fullScreen={isMobile}>
      <DialogContent sx={{ p: 2.5 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
          <Typography variant="h3" sx={{ flexGrow: 1 }}>
            {t('sale.pay')}
          </Typography>
          <IconButton size="small" onClick={onClose}>
            <CloseRounded />
          </IconButton>
        </Box>

        {/* Jami — eng katta raqam */}
        <Box
          sx={{
            p: 2,
            mb: 2,
            borderRadius: '14px',
            bgcolor: `${c.accent}12`,
            border: `1px solid ${c.accent}33`,
            textAlign: 'center',
          }}
        >
          <Typography variant="caption" sx={{ textTransform: 'uppercase', letterSpacing: '0.06em' }}>
            {t('sale.total')}
          </Typography>
          <Typography className="num" sx={{ fontWeight: 800, fontSize: '2rem', color: c.accent, lineHeight: 1.2 }}>
            {money(totals.total)}
          </Typography>
        </Box>

        {/* To'lov turi */}
        <Tabs
          value={type}
          onChange={(_, v) => setType(v)}
          variant="fullWidth"
          sx={{
            mb: 2,
            bgcolor: c.surfaceAlt,
            borderRadius: '12px',
            p: 0.5,
            minHeight: 44,
            '& .MuiTabs-indicator': { display: 'none' },
            '& .Mui-selected': { bgcolor: `${c.accent}22`, borderRadius: '9px', color: `${c.accent} !important` },
          }}
        >
          {availableTypes.map((item) => (
            <Tab
              key={item.key}
              value={item.key}
              icon={item.icon}
              iconPosition="start"
              label={t(item.labelKey)}
              sx={{ minHeight: 38, borderRadius: '9px', fontSize: '0.78rem', gap: 0.5 }}
            />
          ))}
        </Tabs>

        {/* Naqd: olingan pul va qaytim */}
        {type === 'cash' && (
          <>
            <TextField
              value={received}
              onChange={(e) => setReceived(e.target.value.replace(/\D/g, ''))}
              label={t('sale.received')}
              fullWidth
              error={notEnough}
              helperText={notEnough ? t('sale.outOfStock') : ' '}
              inputProps={{
                inputMode: 'numeric',
                style: { fontSize: 22, fontWeight: 700, textAlign: 'right' },
              }}
              sx={{ mb: 1 }}
            />

            <Stack direction="row" spacing={0.75} sx={{ mb: 1.5, flexWrap: 'wrap', gap: 0.75 }}>
              <Button
                size="small"
                variant="outlined"
                onClick={() => setReceived(String(Math.ceil(totals.total)))}
                sx={{ minHeight: 34, flexGrow: 1 }}
              >
                = {money(totals.total)}
              </Button>
              {QUICK_AMOUNTS.filter((a) => a >= totals.total).slice(0, 3).map((amount) => (
                <Button
                  key={amount}
                  size="small"
                  variant="outlined"
                  onClick={() => setReceived(String(amount))}
                  sx={{ minHeight: 34 }}
                >
                  {money(amount)}
                </Button>
              ))}
            </Stack>

            {receivedNum > 0 && (
              <Box
                sx={{
                  p: 1.5,
                  mb: 1.5,
                  borderRadius: '12px',
                  bgcolor: c.surfaceAlt,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <Typography sx={{ fontWeight: 600 }}>{t('sale.change')}</Typography>
                <Typography className="num" sx={{ fontWeight: 800, fontSize: '1.3rem', color: c.info }}>
                  {money(change)}
                </Typography>
              </Box>
            )}

            {/* Numpad */}
            <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 0.75, mb: 2 }}>
              {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
                <NumButton key={n} onClick={() => press(n)}>
                  {n}
                </NumButton>
              ))}
              <NumButton onClick={() => press('000')}>000</NumButton>
              <NumButton onClick={() => press(0)}>0</NumButton>
              <NumButton onClick={backspace}>
                <BackspaceOutlined fontSize="small" />
              </NumButton>
            </Box>
          </>
        )}

        {type === 'debt' && !cart.customerId && (
          <Typography variant="body2" sx={{ color: c.warn, mb: 2, textAlign: 'center' }}>
            {t('sale.selectCustomer')}
          </Typography>
        )}

        <Button
          variant="contained"
          size="large"
          fullWidth
          disabled={!canSubmit}
          onClick={submit}
          sx={{ minHeight: 56, fontSize: '1.05rem' }}
        >
          {busy ? t('common.loading') : `${t('sale.pay')} · ${money(totals.total)}`}
        </Button>
      </DialogContent>
    </Dialog>
  );
}

function NumButton({ children, onClick }) {
  const theme = useTheme();
  const c = theme.palette.custom;

  return (
    <Button
      onClick={onClick}
      sx={{
        minHeight: 50,
        fontSize: '1.2rem',
        fontWeight: 700,
        bgcolor: c.surfaceAlt,
        color: c.text,
        borderRadius: '12px',
        '&:hover': { bgcolor: c.border },
        '&:active': { transform: 'scale(0.95)' },
      }}
    >
      {children}
    </Button>
  );
}
