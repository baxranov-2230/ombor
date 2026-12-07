/**
 * Tovar kartochkasi.
 *
 * Maydonlar uch blokka bo'lingan: asosiy, narxlar, qo'shimcha. Bir
 * ustunga yigirmata maydon tizib qo'yish formani "anketa" ga
 * aylantiradi, blok esa qaysi qismini to'ldirish shartligini ko'rsatadi.
 *
 * Qoldiq FAQAT yangi tovarda tahrirlanadi: mavjud tovarning qoldig'i
 * hujjat orqali o'zgaradi, aks holda "kim va nima uchun o'zgartirdi"
 * degan savol javobsiz qolardi.
 */
import { useEffect, useState } from 'react';
import {
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControlLabel,
  InputAdornment,
  MenuItem,
  Switch,
  TextField,
  Typography,
  useTheme,
} from '@mui/material';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import { errorMessage, productApi } from '../../api';
import { money } from '../../utils/format';
import useAuthStore from '../../store/authStore';
import useUiStore from '../../store/uiStore';

// Eski do'konlar uchun zaxira: `/auth/me` birliklarni bermasa.
const FALLBACK_UNITS = ['dona', 'kg', 'litr', 'metr', 'quti', 'paket'].map((code) => ({
  code,
  fractional: ['kg', 'litr', 'metr'].includes(code),
}));

const EMPTY = {
  name: '',
  search_keywords: '',
  category_id: '',
  barcode: '',
  sku: '',
  cost_price: '',
  sale_price: '',
  wholesale_price: '',
  wholesale_min_qty: '',
  stock: '',
  unit: 'dona',
  allow_fractional: false,
  low_stock_threshold: '',
  is_favorite: false,
  is_active: true,
  shop_visible: false,
  shop_discount_percent: '',
};

export default function ProductFormDialog({ open, product, categories, onClose }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const can = useAuthStore((s) => s.can);
  const showCost = can('can_view_purchase_price');
  const canChangePrice = can('can_change_price');
  const lang = useUiStore((s) => s.lang);

  // O'lchov birliklari do'kon turidan keladi (xozmak, oziq-ovqat,
  // kiyim ...). Tahrirlanayotgan tovarning birligi ro'yxatda bo'lmasa
  // (tur keyin o'zgargan) — u ham qo'shiladi, aks holda select bo'sh
  // ko'rinib, saqlashda birlik yo'qolardi.
  const storeUnits = useAuthStore((s) => s.store?.units);
  const baseUnits = storeUnits?.length ? storeUnits : FALLBACK_UNITS;
  const unitLabel = (u) =>
    (lang === 'ru' ? u.label_ru : u.label_uz) || t(`units.${u.code}`, u.code);

  const isNew = !product?.id;
  const [form, setForm] = useState(EMPTY);

  useEffect(() => {
    if (!open) return;
    if (product?.id) {
      // `??` emas `||`: backend nolni ham qaytaradi, va bo'sh maydon
      // "0" bo'lib ko'rinmasligi kerak.
      setForm({
        ...EMPTY,
        ...product,
        category_id: product.category_id || '',
        search_keywords: product.search_keywords || '',
        barcode: product.barcode || '',
        sku: product.sku || '',
        cost_price: product.cost_price ?? '',
        sale_price: product.sale_price ?? '',
        wholesale_price: Number(product.wholesale_price) || '',
        wholesale_min_qty: Number(product.wholesale_min_qty) || '',
        low_stock_threshold: product.low_stock_threshold ?? '',
        shop_discount_percent: Number(product.shop_discount_percent) || '',
      });
    } else {
      // Yangi tovar — do'kon turining birinchi (asosiy) birligi bilan.
      const first = baseUnits[0];
      setForm({ ...EMPTY, unit: first.code, allow_fractional: Boolean(first.fractional) });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, product]);

  const units = baseUnits.some((u) => u.code === form.unit)
    ? baseUnits
    : [...baseUnits, { code: form.unit, fractional: form.allow_fractional }];

  // Birlik tanlanganda "kasrli miqdor" unga moslanadi (kg, metr — ha;
  // dona, juft — yo'q). Keyin qo'lda o'zgartirish mumkin.
  const changeUnit = (e) => {
    const unit = units.find((u) => u.code === e.target.value);
    setForm((f) => ({ ...f, unit: e.target.value, allow_fractional: Boolean(unit?.fractional) }));
  };

  const set = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setForm((f) => ({ ...f, [field]: value }));
  };

  const mutation = useMutation({
    mutationFn: (payload) =>
      isNew ? productApi.create(payload) : productApi.update(product.id, payload),
    onSuccess: () => {
      toast.success(t('common.success'));
      queryClient.invalidateQueries({ queryKey: ['products'] });
      queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
      onClose();
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const submit = (e) => {
    e.preventDefault();

    // Bo'sh matn maydonlari NULL bo'lib ketishi kerak, bo'sh sonlar —
    // nol. Backend `""` ni son sifatida qabul qilmaydi.
    const num = (v) => (v === '' || v === null ? 0 : Number(v));
    const text = (v) => (String(v || '').trim() || null);

    const payload = {
      name: form.name.trim(),
      search_keywords: text(form.search_keywords),
      category_id: form.category_id || null,
      barcode: text(form.barcode),
      sku: text(form.sku),
      sale_price: num(form.sale_price),
      wholesale_price: num(form.wholesale_price),
      wholesale_min_qty: num(form.wholesale_min_qty),
      unit: form.unit,
      allow_fractional: form.allow_fractional,
      low_stock_threshold: form.low_stock_threshold === '' ? null : num(form.low_stock_threshold),
      is_favorite: form.is_favorite,
      is_active: form.is_active,
      shop_visible: form.shop_visible,
      shop_discount_percent: num(form.shop_discount_percent),
    };

    // Tannarxni ko'ra olmaydigan xodim uni yubormasligi ham kerak —
    // aks holda bo'sh maydon mavjud qiymatni nolga tushirardi.
    if (showCost) payload.cost_price = num(form.cost_price);
    if (isNew) payload.stock = num(form.stock);

    mutation.mutate(payload);
  };

  const profit =
    Number(form.sale_price || 0) - Number(form.cost_price || 0);
  const marginPercent =
    Number(form.cost_price) > 0 ? (profit / Number(form.cost_price)) * 100 : null;

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth PaperProps={{ component: 'form', onSubmit: submit }}>
      <DialogTitle sx={{ fontWeight: 700 }}>
        {isNew ? t('product.add') : t('product.edit')}
      </DialogTitle>

      <DialogContent>
        <Box sx={{ display: 'grid', gap: 2, pt: 0.5 }}>
          <TextField
            label={t('product.name')}
            value={form.name}
            onChange={set('name')}
            required
            fullWidth
            autoFocus
          />

          {/* Kassadagi (ovozli ham) qidiruv nom bilan birga shu matn
              bo'yicha izlaydi: xalqona nom, ruscha nomi, rangi, turi. */}
          <TextField
            label={t('product.searchKeywords')}
            value={form.search_keywords}
            onChange={set('search_keywords')}
            placeholder={t('product.searchKeywordsPlaceholder')}
            helperText={t('product.searchKeywordsHint')}
            fullWidth
            multiline
            minRows={2}
            maxRows={5}
            inputProps={{ maxLength: 1000 }}
          />

          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
            <TextField select label={t('product.category')} value={form.category_id} onChange={set('category_id')} fullWidth>
              <MenuItem value="">{t('product.noCategory')}</MenuItem>
              {categories.map((cat) => (
                <MenuItem key={cat.id} value={cat.id}>{cat.name}</MenuItem>
              ))}
            </TextField>

            <TextField select label={t('product.unit')} value={form.unit} onChange={changeUnit} fullWidth>
              {units.map((u) => (
                <MenuItem key={u.code} value={u.code}>{unitLabel(u)}</MenuItem>
              ))}
            </TextField>
          </Box>

          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
            <TextField label={t('product.barcode')} value={form.barcode} onChange={set('barcode')} fullWidth />
            <TextField label={t('product.sku')} value={form.sku} onChange={set('sku')} fullWidth />
          </Box>

          <Divider sx={{ borderColor: c.border }}>
            <Typography variant="caption">{t('product.salePrice')}</Typography>
          </Divider>

          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
            {showCost && (
              <TextField
                label={t('product.costPrice')}
                value={form.cost_price}
                onChange={set('cost_price')}
                type="number"
                disabled={!canChangePrice}
                fullWidth
                inputProps={{ min: 0, step: 'any' }}
              />
            )}
            <TextField
              label={t('product.salePrice')}
              value={form.sale_price}
              onChange={set('sale_price')}
              type="number"
              disabled={!canChangePrice}
              required
              fullWidth
              inputProps={{ min: 0, step: 'any' }}
            />
          </Box>

          {/* Foyda darhol ko'rinadi — narx qo'yayotgan odam uni
              kalkulyatorda hisoblab o'tirmasligi kerak. */}
          {showCost && Number(form.sale_price) > 0 && Number(form.cost_price) > 0 && (
            <Box
              sx={{
                p: 1.25,
                borderRadius: '10px',
                bgcolor: profit >= 0 ? `${c.accent}12` : `${c.danger}12`,
                display: 'flex',
                justifyContent: 'space-between',
              }}
            >
              <Typography variant="body2">{t('product.profit')}</Typography>
              <Typography
                variant="body2"
                className="num"
                sx={{ fontWeight: 700, color: profit >= 0 ? c.accent : c.danger }}
              >
                {money(profit)}
                {marginPercent !== null && ` · ${marginPercent.toFixed(1)}%`}
              </Typography>
            </Box>
          )}

          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
            <TextField
              label={t('product.wholesalePrice')}
              value={form.wholesale_price}
              onChange={set('wholesale_price')}
              type="number"
              disabled={!canChangePrice}
              fullWidth
              inputProps={{ min: 0, step: 'any' }}
            />
            <TextField
              label={t('product.wholesaleMinQty')}
              value={form.wholesale_min_qty}
              onChange={set('wholesale_min_qty')}
              type="number"
              disabled={!canChangePrice}
              fullWidth
              inputProps={{ min: 0, step: 'any' }}
              helperText={Number(form.wholesale_price) > 0 && !Number(form.wholesale_min_qty) ? t('common.error') : ' '}
              error={Number(form.wholesale_price) > 0 && !Number(form.wholesale_min_qty)}
            />
          </Box>

          <Divider sx={{ borderColor: c.border }}>
            <Typography variant="caption">{t('product.stock')}</Typography>
          </Divider>

          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
            {isNew ? (
              <TextField
                label={t('product.stock')}
                value={form.stock}
                onChange={set('stock')}
                type="number"
                fullWidth
                inputProps={{ step: 'any' }}
              />
            ) : (
              <TextField
                label={t('product.stock')}
                value={form.stock}
                disabled
                fullWidth
                helperText={t('nav.stockin')}
              />
            )}

            <TextField
              label={t('product.lowThreshold')}
              value={form.low_stock_threshold}
              onChange={set('low_stock_threshold')}
              type="number"
              fullWidth
              inputProps={{ min: 0, step: 'any' }}
            />
          </Box>

          <Box sx={{ display: 'grid', gap: 0.5 }}>
            <FormControlLabel
              control={<Switch checked={form.allow_fractional} onChange={set('allow_fractional')} />}
              label={t('product.fractional')}
            />
            <FormControlLabel
              control={<Switch checked={form.is_favorite} onChange={set('is_favorite')} />}
              label={t('product.favorite')}
            />
            <FormControlLabel
              control={<Switch checked={form.is_active} onChange={set('is_active')} />}
              label={t('product.active')}
            />
            <FormControlLabel
              control={<Switch checked={form.shop_visible} onChange={set('shop_visible')} />}
              label={t('product.shopVisible')}
            />
          </Box>

          {form.shop_visible && (
            <TextField
              label={t('product.shopDiscount')}
              value={form.shop_discount_percent}
              onChange={set('shop_discount_percent')}
              type="number"
              fullWidth
              inputProps={{ min: 0, max: 100, step: 'any' }}
              InputProps={{ endAdornment: <InputAdornment position="end">%</InputAdornment> }}
            />
          )}
        </Box>
      </DialogContent>

      <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
        <Button onClick={onClose} color="inherit">{t('common.cancel')}</Button>
        <Button type="submit" variant="contained" disabled={mutation.isPending || !form.name.trim()}>
          {mutation.isPending ? t('common.loading') : t('common.save')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
