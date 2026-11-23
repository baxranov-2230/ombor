/**
 * Hujjat satrlari muharriri — kirim, hisobdan chiqarish, audit va
 * qaytarish uchun umumiy.
 *
 * To'rtta ekran bir xil ishni bajaradi: tovar tanlash, miqdor kiritish,
 * satrni o'chirish. Farqi faqat qo'shimcha ustunlarda (kirimda narx,
 * auditda "sanoqda qancha"), va u `columns` orqali beriladi.
 *
 * Tovar shtrix-kod bilan ham qo'shiladi: omborchi ham skaner bilan
 * ishlaydi, xuddi kassir kabi.
 */
import { useMemo, useState } from 'react';
import {
  Autocomplete,
  Box,
  IconButton,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
  useTheme,
} from '@mui/material';
import { CloseRounded } from '@mui/icons-material';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';

import { productApi } from '../../api';
import { money, qty as fmtQty } from '../../utils/format';

export default function ProductLinesEditor({
  lines,
  onChange,
  // Qo'shimcha ustunlar: [{ key, label, type, width, defaultFrom }]
  columns = [],
  showStock = true,
  showTotal = true,
}) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;
  const [picked, setPicked] = useState(null);

  const { data: products = [] } = useQuery({
    queryKey: ['pos-catalog'],
    queryFn: productApi.posCatalog,
    staleTime: 5 * 60_000,
  });

  // Allaqachon qo'shilgan tovarlar ro'yxatdan chiqariladi: bitta
  // hujjatda bir tovar ikki satrda turishi chalkashlik keltiradi.
  const available = useMemo(() => {
    const used = new Set(lines.map((l) => l.product_id));
    return products.filter((p) => !used.has(p.id));
  }, [products, lines]);

  const addProduct = (product) => {
    if (!product) return;
    const line = {
      product_id: product.id,
      name: product.name,
      unit: product.unit,
      stock: Number(product.stock),
      qty: 1,
    };
    // Ustunlarning boshlang'ich qiymati tovardan olinadi (masalan,
    // kirimda tannarx, auditda hisobdagi qoldiq).
    columns.forEach((col) => {
      if (col.defaultFrom) line[col.key] = Number(product[col.defaultFrom]) || 0;
      else if (col.defaultValue !== undefined) line[col.key] = col.defaultValue;
    });
    onChange([...lines, line]);
    setPicked(null);
  };

  const update = (productId, field, value) => {
    onChange(lines.map((l) => (l.product_id === productId ? { ...l, [field]: value } : l)));
  };

  const remove = (productId) => {
    onChange(lines.filter((l) => l.product_id !== productId));
  };

  const total = lines.reduce(
    (sum, l) => sum + Number(l.qty || 0) * Number(l.cost_price ?? l.price ?? 0),
    0,
  );

  return (
    <Box>
      <Autocomplete
        value={picked}
        onChange={(_, value) => addProduct(value)}
        options={available}
        getOptionLabel={(option) => option.name}
        // Nom bo'yicha ham, shtrix-kod bo'yicha ham topilsin.
        filterOptions={(options, { inputValue }) => {
          const term = inputValue.trim().toLowerCase();
          if (!term) return options.slice(0, 50);
          return options
            .filter((o) => o.name.toLowerCase().includes(term) || (o.barcode || '').includes(term))
            .slice(0, 50);
        }}
        renderOption={(props, option) => (
          <Box component="li" {...props} key={option.id} sx={{ display: 'flex', gap: 1 }}>
            <Typography sx={{ flexGrow: 1, fontSize: '0.88rem' }}>{option.name}</Typography>
            <Typography variant="caption" className="num">
              {fmtQty(option.stock)} {option.unit}
            </Typography>
          </Box>
        )}
        renderInput={(params) => (
          <TextField {...params} label={t('sale.search')} placeholder={t('sale.search')} autoFocus />
        )}
        sx={{ mb: 2 }}
      />

      {lines.length > 0 && (
        <Paper sx={{ borderRadius: '12px', bgcolor: c.surfaceAlt, overflow: 'hidden' }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t('product.name')}</TableCell>
                {showStock && <TableCell align="right">{t('product.stock')}</TableCell>}
                <TableCell align="right" width={110}>{t('sale.qty')}</TableCell>
                {columns.map((col) => (
                  <TableCell key={col.key} align="right" width={col.width || 120}>
                    {col.label}
                  </TableCell>
                ))}
                {showTotal && <TableCell align="right">{t('common.total')}</TableCell>}
                <TableCell width={40} />
              </TableRow>
            </TableHead>
            <TableBody>
              {lines.map((line) => (
                <TableRow key={line.product_id}>
                  <TableCell>
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>{line.name}</Typography>
                  </TableCell>

                  {showStock && (
                    <TableCell align="right" className="num">
                      <Typography variant="caption">
                        {fmtQty(line.stock)} {line.unit}
                      </Typography>
                    </TableCell>
                  )}

                  <TableCell align="right">
                    <TextField
                      value={line.qty}
                      onChange={(e) => update(line.product_id, 'qty', e.target.value.replace(/[^\d.]/g, ''))}
                      variant="standard"
                      InputProps={{ disableUnderline: true }}
                      inputProps={{
                        inputMode: 'decimal',
                        style: { textAlign: 'right', fontWeight: 700, fontSize: 14 },
                      }}
                    />
                  </TableCell>

                  {columns.map((col) => (
                    <TableCell key={col.key} align="right">
                      <TextField
                        value={line[col.key] ?? ''}
                        onChange={(e) => update(line.product_id, col.key, e.target.value.replace(/[^\d.]/g, ''))}
                        variant="standard"
                        InputProps={{ disableUnderline: true }}
                        inputProps={{ inputMode: 'decimal', style: { textAlign: 'right', fontSize: 14 } }}
                      />
                    </TableCell>
                  ))}

                  {showTotal && (
                    <TableCell align="right" className="num" sx={{ fontWeight: 700 }}>
                      {money(Number(line.qty || 0) * Number(line.cost_price ?? line.price ?? 0))}
                    </TableCell>
                  )}

                  <TableCell>
                    <IconButton size="small" onClick={() => remove(line.product_id)}>
                      <CloseRounded sx={{ fontSize: 16 }} />
                    </IconButton>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          {showTotal && (
            <Box
              sx={{
                p: 1.5,
                display: 'flex',
                justifyContent: 'space-between',
                borderTop: `1px solid ${c.border}`,
              }}
            >
              <Typography sx={{ fontWeight: 600 }}>{t('common.total')}</Typography>
              <Typography className="num" sx={{ fontWeight: 800, color: c.accent }}>
                {money(total)}
              </Typography>
            </Box>
          )}
        </Paper>
      )}
    </Box>
  );
}
