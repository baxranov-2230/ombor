/**
 * Savat paneli.
 *
 * Keng ekranda — o'ng ustunda doim ochiq. Telefonda — pastdan
 * chiqadigan oyna: u yerda ikkita ustunga joy yo'q, va savat tovar
 * tanlashga xalaqit bermasligi kerak.
 *
 * Pastdagi «To'lash» tugmasi ekrandagi eng katta element — kassir uni
 * qaramasdan ham topa olishi kerak.
 */
import { useState } from 'react';
import {
  Badge,
  Box,
  Button,
  Divider,
  Drawer,
  IconButton,
  Paper,
  Stack,
  TextField,
  Tooltip,
  Typography,
  useTheme,
} from '@mui/material';
import {
  AddRounded,
  CloseRounded,
  DeleteOutlineRounded,
  LocalOfferOutlined,
  PauseCircleOutlineRounded,
  PersonAddAltRounded,
  RemoveRounded,
  WarningAmberRounded,
} from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import CustomerPicker from './CustomerPicker';
import EmptyState from '../common/EmptyState';
import useAuthStore from '../../store/authStore';
import useCartStore from '../../store/cartStore';
import { money, qty as fmtQty } from '../../utils/format';

function CartBody({ currency, heldCount, onOpenHeld, onHold, onPay, onDebt, onClose }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;

  const cart = useCartStore();
  const can = useAuthStore((s) => s.can);
  const totals = cart.totals();
  const shortages = cart.shortages();

  const [customerOpen, setCustomerOpen] = useState(false);
  const [customerName, setCustomerName] = useState('');
  const [discountInput, setDiscountInput] = useState('');

  const canChangePrice = can('can_change_price');
  const canDebt = can('can_sell_debt');

  return (
    <Paper
      sx={{
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        borderRadius: { xs: '18px 18px 0 0', lg: '16px' },
        bgcolor: c.surface,
        overflow: 'hidden',
      }}
    >
      {/* Sarlavha */}
      <Box
        sx={{
          px: 2,
          py: 1.5,
          display: 'flex',
          alignItems: 'center',
          gap: 1,
          borderBottom: `1px solid ${c.border}`,
        }}
      >
        <Typography sx={{ fontWeight: 700, flexGrow: 1 }}>
          {t('sale.cart')}
          {totals.count > 0 && (
            <Typography component="span" variant="caption" sx={{ ml: 1 }}>
              {totals.count}
            </Typography>
          )}
        </Typography>

        <Tooltip title={t('sale.held')}>
          <IconButton size="small" onClick={onOpenHeld}>
            <Badge badgeContent={heldCount} color="warning">
              <PauseCircleOutlineRounded fontSize="small" />
            </Badge>
          </IconButton>
        </Tooltip>

        {cart.items.length > 0 && (
          <Tooltip title={t('sale.clear')}>
            <IconButton size="small" onClick={cart.clear} sx={{ color: c.danger }}>
              <DeleteOutlineRounded fontSize="small" />
            </IconButton>
          </Tooltip>
        )}

        {onClose && (
          <IconButton size="small" onClick={onClose}>
            <CloseRounded fontSize="small" />
          </IconButton>
        )}
      </Box>

      {/* Satrlar */}
      <Box sx={{ flexGrow: 1, overflowY: 'auto', minHeight: 0 }}>
        {cart.items.length === 0 ? (
          <EmptyState title={t('sale.emptyCart')} hint={t('sale.emptyCartHint')} />
        ) : (
          cart.items.map((item) => {
            const short = item.qty > item.stock;
            const priceChanged = item.price !== item.catalog_price;
            const lineTotal = item.price * item.qty - (item.discount || 0);

            return (
              <Box
                key={item.product_id}
                sx={{
                  px: 2,
                  py: 1.25,
                  borderBottom: `1px solid ${c.border}66`,
                  // Qoldiqdan oshgan satr sariq chiziq bilan
                  // belgilanadi: kassir buni to'lovdan OLDIN ko'rishi
                  // kerak, keyin emas.
                  borderLeft: short ? `3px solid ${c.warn}` : '3px solid transparent',
                }}
              >
                <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1 }}>
                  <Typography sx={{ fontWeight: 600, fontSize: '0.87rem', flexGrow: 1, lineHeight: 1.35 }}>
                    {item.name}
                  </Typography>
                  <IconButton size="small" onClick={() => cart.remove(item.product_id)} sx={{ mt: -0.5 }}>
                    <CloseRounded sx={{ fontSize: 15 }} />
                  </IconButton>
                </Box>

                {short && (
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mt: 0.25 }}>
                    <WarningAmberRounded sx={{ fontSize: 13, color: c.warn }} />
                    <Typography variant="caption" sx={{ color: c.warn, fontSize: '0.7rem' }}>
                      {t('sale.outOfStock')}: {fmtQty(item.stock)} {item.unit}
                    </Typography>
                  </Box>
                )}

                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 0.75 }}>
                  {/* Miqdor: minus / maydon / plus */}
                  <Box sx={{ display: 'flex', alignItems: 'center', bgcolor: c.surfaceAlt, borderRadius: '10px' }}>
                    <IconButton
                      size="small"
                      onClick={() =>
                        cart.setQty(item.product_id, Math.max(0, item.qty - (item.allow_fractional ? 0.5 : 1)))
                      }
                    >
                      <RemoveRounded sx={{ fontSize: 16 }} />
                    </IconButton>
                    <TextField
                      value={item.qty}
                      onChange={(e) => {
                        const v = e.target.value.replace(',', '.');
                        if (v === '' || /^\d*\.?\d*$/.test(v)) cart.setQty(item.product_id, v || 0);
                      }}
                      variant="standard"
                      InputProps={{ disableUnderline: true }}
                      inputProps={{
                        inputMode: item.allow_fractional ? 'decimal' : 'numeric',
                        style: { textAlign: 'center', width: 46, fontWeight: 700, fontSize: 15 },
                      }}
                    />
                    <IconButton
                      size="small"
                      onClick={() => cart.setQty(item.product_id, item.qty + (item.allow_fractional ? 0.5 : 1))}
                    >
                      <AddRounded sx={{ fontSize: 16 }} />
                    </IconButton>
                  </Box>

                  {/* Narx — ruxsat bo'lsa tahrirlanadi */}
                  <TextField
                    value={item.price}
                    onChange={(e) => cart.setPrice(item.product_id, e.target.value.replace(/[^\d.]/g, ''))}
                    disabled={!canChangePrice}
                    variant="standard"
                    InputProps={{ disableUnderline: true }}
                    inputProps={{
                      inputMode: 'numeric',
                      style: {
                        textAlign: 'right',
                        width: 84,
                        fontSize: 14,
                        // O'zgartirilgan narx boshqa rangda: chekda
                        // ham shu farq ko'rinadi.
                        color: priceChanged ? c.warn : c.textMuted,
                      },
                    }}
                  />

                  <Typography className="num" sx={{ fontWeight: 700, ml: 'auto', fontSize: '0.95rem' }}>
                    {money(lineTotal)}
                  </Typography>
                </Box>
              </Box>
            );
          })
        )}
      </Box>

      {/* Yakun */}
      {cart.items.length > 0 && (
        <Box sx={{ p: 2, borderTop: `1px solid ${c.border}`, bgcolor: c.surfaceAlt }}>
          {/* Mijoz */}
          <Button
            fullWidth
            size="small"
            startIcon={<PersonAddAltRounded />}
            onClick={() => setCustomerOpen(true)}
            sx={{
              justifyContent: 'flex-start',
              mb: 1.25,
              color: cart.customerId ? c.accent : c.textMuted,
              bgcolor: cart.customerId ? `${c.accent}14` : 'transparent',
            }}
          >
            {cart.customerId ? customerName || t('sale.customer') : t('sale.selectCustomer')}
          </Button>

          {/* Chegirma */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.25 }}>
            <LocalOfferOutlined sx={{ fontSize: 17, color: c.textMuted }} />
            <TextField
              size="small"
              placeholder={t('sale.discount')}
              value={discountInput}
              onChange={(e) => {
                const v = e.target.value.replace(/[^\d.%]/g, '');
                setDiscountInput(v);
                // "10%" — foiz, "10000" — summa. Bitta maydon
                // ikkalasini ham qabul qiladi: kassir qaysi
                // biri kerakligini o'zi biladi va tugma
                // izlab o'tirmasligi kerak.
                const isPercent = v.endsWith('%');
                cart.setDiscount(parseFloat(v) || 0, isPercent);
              }}
              inputProps={{ inputMode: 'decimal', style: { fontSize: 14 } }}
              sx={{ flexGrow: 1 }}
            />
          </Box>

          <Stack spacing={0.5} sx={{ mb: 1.5 }}>
            <Row label={t('sale.subtotal')} value={money(totals.subtotal)} muted />
            {totals.discountTotal > 0 && (
              <Row label={t('sale.discount')} value={`− ${money(totals.discountTotal)}`} color={c.warn} />
            )}
            <Divider sx={{ my: 0.5, borderColor: c.border }} />
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
              <Typography sx={{ fontWeight: 700 }}>{t('sale.total')}</Typography>
              <Typography className="num" sx={{ fontWeight: 800, fontSize: '1.4rem', color: c.accent }}>
                {money(totals.total)}
              </Typography>
            </Box>
          </Stack>

          <Stack direction="row" spacing={1}>
            <Button variant="outlined" onClick={onHold} sx={{ flexShrink: 0, minWidth: 44, px: 1.5 }}>
              <PauseCircleOutlineRounded fontSize="small" />
            </Button>
            {canDebt && (
              <Button variant="outlined" color="warning" onClick={onDebt} sx={{ flexShrink: 0 }}>
                {t('sale.payDebt')}
              </Button>
            )}
            <Button variant="contained" size="large" onClick={onPay} sx={{ flexGrow: 1, fontSize: '1.02rem' }}>
              {t('sale.pay')}
            </Button>
          </Stack>

          {shortages.length > 0 && (
            <Typography variant="caption" sx={{ color: c.warn, display: 'block', mt: 1, textAlign: 'center' }}>
              <WarningAmberRounded sx={{ fontSize: 13, verticalAlign: -2, mr: 0.5 }} />
              {shortages.length} ta tovar qoldiqdan ko'p
            </Typography>
          )}
        </Box>
      )}

      <CustomerPicker
        open={customerOpen}
        onClose={() => setCustomerOpen(false)}
        onPick={(customer) => {
          cart.setCustomer(customer?.id || null);
          setCustomerName(customer?.name || '');
          setCustomerOpen(false);
        }}
      />
    </Paper>
  );
}

function Row({ label, value, muted, color }) {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
      <Typography variant="body2" color={muted ? 'text.secondary' : 'text.primary'}>
        {label}
      </Typography>
      <Typography variant="body2" className="num" sx={{ fontWeight: 600, color }}>
        {value}
      </Typography>
    </Box>
  );
}

export default function CartPanel({ mobile, open, onClose, ...rest }) {
  if (!mobile) return <CartBody {...rest} />;

  return (
    <Drawer
      anchor="bottom"
      open={open}
      onClose={onClose}
      PaperProps={{
        sx: {
          height: '85dvh',
          borderRadius: '18px 18px 0 0',
          backgroundImage: 'none',
          border: 'none',
        },
      }}
    >
      <CartBody {...rest} onClose={onClose} />
    </Drawer>
  );
}
