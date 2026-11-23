/**
 * Shtrix-kod yorliqlarini chop etish.
 *
 * Kodi yo'q tovarga avval ichki EAN-13 kod beriladi (20 bilan
 * boshlanadigan diapazon — u hech bir ishlab chiqaruvchining kodi
 * bilan to'qnashmaydi), keyin yorliqlar varaqqa joylashtiriladi.
 */
import { useMemo, useState } from 'react';
import {
  Box, Button, Checkbox, IconButton, MenuItem, Paper, Table, TableBody,
  TableCell, TableHead, TableRow, TextField, Typography, useTheme,
} from '@mui/material';
import { PrintOutlined, QrCode2Rounded } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import EmptyState from '../components/common/EmptyState';
import LoadingScreen from '../components/common/LoadingScreen';
import PageHeader from '../components/common/PageHeader';
import { errorMessage, labelApi, productApi } from '../api';
import { money } from '../utils/format';
import useAuthStore from '../store/authStore';
import useDebounce from '../utils/useDebounce';

// Yorliq o'lchamlari (mm). Eng ko'p tarqalgan uch format.
const SHEETS = [
  { key: '58x40', w: 58, h: 40, perRow: 1, label: '58×40 mm (rulon)' },
  { key: '40x30', w: 40, h: 30, perRow: 1, label: '40×30 mm (rulon)' },
  { key: 'a4-65', w: 38, h: 21, perRow: 5, label: 'A4 · 65 ta yorliq' },
];

export default function LabelsPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;
  const store = useAuthStore((s) => s.store);

  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState({}); // { productId: nusxalar soni }
  const [sheet, setSheet] = useState('58x40');

  const debounced = useDebounce(search, 300);

  const { data: products = [], isLoading } = useQuery({
    queryKey: ['pos-catalog'],
    queryFn: productApi.posCatalog,
  });

  const issueMutation = useMutation({
    mutationFn: (ids) => labelApi.issue(ids),
    onSuccess: (issued) => {
      toast.success(`${issued.length} ta tovarga kod berildi`);
      queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
      queryClient.invalidateQueries({ queryKey: ['products'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const filtered = useMemo(() => {
    const term = debounced.trim().toLowerCase();
    if (!term) return products.slice(0, 100);
    return products.filter(
      (p) => p.name.toLowerCase().includes(term) || (p.barcode || '').includes(term),
    ).slice(0, 100);
  }, [products, debounced]);

  const chosen = products.filter((p) => selected[p.id] > 0);
  const noBarcode = chosen.filter((p) => !p.barcode);
  const totalLabels = chosen.reduce((sum, p) => sum + selected[p.id], 0);
  const layout = SHEETS.find((s) => s.key === sheet);

  const handlePrint = () => {
    if (noBarcode.length > 0) {
      toast.error(`${noBarcode.length} ta tovarda shtrix-kod yo'q`);
      return;
    }

    const win = window.open('', '_blank', 'width=800,height=900');
    if (!win) return;

    // Har bir yorliq uchun nusxalar soniga qarab takrorlanadi.
    const cells = chosen.flatMap((p) =>
      Array.from({ length: selected[p.id] }).map(
        () => `
        <div class="label">
          <div class="name">${escapeHtml(p.name)}</div>
          <img src="${labelApi.renderUrl(p.barcode, p.barcode.length === 13 ? 'ean13' : 'code128')}" />
          <div class="price">${money(p.sale_price)} ${store?.currency || ''}</div>
        </div>`,
      ),
    );

    win.document.write(`
      <!doctype html><html><head><meta charset="utf-8"><title>Yorliqlar</title>
      <style>
        @page { size: ${layout.perRow > 1 ? 'A4' : `${layout.w}mm ${layout.h}mm`}; margin: ${layout.perRow > 1 ? '8mm' : '1mm'}; }
        body { margin: 0; font-family: Arial, sans-serif; display: flex; flex-wrap: wrap; gap: 1mm; }
        .label {
          width: ${layout.w}mm; height: ${layout.h}mm;
          display: flex; flex-direction: column; align-items: center; justify-content: space-between;
          padding: 1mm; box-sizing: border-box; overflow: hidden;
          ${layout.perRow > 1 ? 'border: 0.2mm dotted #ccc;' : ''}
          page-break-inside: avoid;
        }
        .name { font-size: ${layout.h > 30 ? 8 : 6}pt; text-align: center; line-height: 1.1;
                display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        .label img { max-width: 100%; height: ${layout.h > 30 ? 12 : 8}mm; object-fit: contain; }
        .price { font-size: ${layout.h > 30 ? 11 : 8}pt; font-weight: bold; }
      </style></head><body>${cells.join('')}</body></html>
    `);
    win.document.close();
    // Rasm (SVG) yuklanishini kutamiz — aks holda bo'sh varaq chiqadi.
    win.onload = () => { win.focus(); win.print(); };
  };

  if (isLoading) return <LoadingScreen />;

  return (
    <Box>
      <PageHeader
        title={t('nav.labels')}
        subtitle={totalLabels > 0 ? `${totalLabels} ta yorliq` : undefined}
        actions={
          <>
            <TextField select size="small" value={sheet} onChange={(e) => setSheet(e.target.value)}
              sx={{ minWidth: 180 }}>
              {SHEETS.map((s) => <MenuItem key={s.key} value={s.key}>{s.label}</MenuItem>)}
            </TextField>
            {noBarcode.length > 0 && (
              <Button variant="outlined" startIcon={<QrCode2Rounded />}
                disabled={issueMutation.isPending}
                onClick={() => issueMutation.mutate(noBarcode.map((p) => p.id))}>
                {noBarcode.length} ta kod berish
              </Button>
            )}
            <Button variant="contained" startIcon={<PrintOutlined />}
              disabled={totalLabels === 0} onClick={handlePrint}>
              {t('common.print')}
            </Button>
          </>
        }
      />

      <TextField
        value={search} onChange={(e) => setSearch(e.target.value)}
        placeholder={t('sale.search')} size="small"
        sx={{ mb: 2, maxWidth: 400, width: '100%' }}
      />

      <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell width={50} />
              <TableCell>{t('product.name')}</TableCell>
              <TableCell>{t('product.barcode')}</TableCell>
              <TableCell align="right">{t('product.salePrice')}</TableCell>
              <TableCell align="right" width={110}>Nusxa</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {filtered.map((p) => (
              <TableRow key={p.id} hover>
                <TableCell>
                  <Checkbox
                    size="small"
                    checked={Boolean(selected[p.id])}
                    onChange={(e) =>
                      setSelected((s) => {
                        const next = { ...s };
                        if (e.target.checked) next[p.id] = 1;
                        else delete next[p.id];
                        return next;
                      })
                    }
                  />
                </TableCell>
                <TableCell sx={{ fontWeight: 600 }}>{p.name}</TableCell>
                <TableCell>
                  <Typography variant="caption" className="num"
                    sx={{ color: p.barcode ? c.textMuted : c.warn }}>
                    {p.barcode || "kod yo'q"}
                  </Typography>
                </TableCell>
                <TableCell align="right" className="num">{money(p.sale_price)}</TableCell>
                <TableCell align="right">
                  <TextField
                    value={selected[p.id] ?? ''}
                    disabled={!selected[p.id]}
                    onChange={(e) => {
                      const v = Number(e.target.value.replace(/\D/g, '')) || 0;
                      setSelected((s) => ({ ...s, [p.id]: v }));
                    }}
                    variant="standard"
                    InputProps={{ disableUnderline: true }}
                    inputProps={{ inputMode: 'numeric', style: { textAlign: 'right', fontWeight: 700 } }}
                  />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>

        {filtered.length === 0 && <EmptyState title={t('common.empty')} />}
      </Paper>
    </Box>
  );
}

/** Yorliqdagi tovar nomi HTML sifatida talqin qilinmasligi kerak. */
function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (ch) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
}
