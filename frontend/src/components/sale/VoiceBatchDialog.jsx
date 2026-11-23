/**
 * Aniqlashtirish oynasi — ro'yxatni aytgandan keyin.
 *
 * Har bir aytilgan tovar — bitta qator:
 *   * yashil — aniq topildi va savatga allaqachon qo'shildi;
 *   * sariq — bir nechta o'xshash tovar: bitta bosish bilan tanlanadi;
 *   * qizil — topilmadi: taxminiy takliflar (bo'lsa) yoki o'tkazib yuborish.
 *
 * Klaviatura: belgilangan (birinchi hal qilinmagan) qator uchun 1–9 —
 * variant tanlash, 0 — o'tkazib yuborish. Hammasi hal qilinsa, oyna o'zi
 * yopiladi.
 */
import { useEffect, useMemo, useState } from 'react';
import {
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Typography,
  useTheme,
} from '@mui/material';
import {
  AddRounded,
  CheckCircleRounded,
  HelpOutlineRounded,
  RemoveRounded,
  SearchOffRounded,
} from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import { money, qty as fmtQty } from '../../utils/format';
import { fitQty } from './voiceUi';

function initialRows(results) {
  return results.map((r) => ({
    ...r,
    qty: Number(r.quantity) || 1,
    // exact_match — savatga qo'shib bo'lingan (VoiceBatch).
    state: r.status === 'exact_match' ? 'added' : 'pending',
    picked: r.status === 'exact_match' ? r.items[0] : null,
  }));
}

export default function VoiceBatchDialog({ open, transcript, results, onPick, onClose }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;

  const [rows, setRows] = useState([]);

  useEffect(() => {
    if (open) setRows(initialRows(results));
  }, [open, results]);

  const active = rows.findIndex((r) => r.state === 'pending');
  const added = rows.filter((r) => r.state === 'added').length;
  const pending = rows.filter((r) => r.state === 'pending').length;

  const update = (index, patch) =>
    setRows((list) => list.map((r, i) => (i === index ? { ...r, ...patch } : r)));

  const pick = (index, product) => {
    const row = rows[index];
    onPick(product, row.qty);
    update(index, { state: 'added', picked: product });
  };

  const skip = (index) => update(index, { state: 'skipped' });

  // Hammasi hal qilindi — qisqa pauzadan keyin yopamiz: kassir oxirgi
  // tanlovi yashil bo'lganini ko'rib ulgursin.
  const allDone = rows.length > 0 && pending === 0;
  useEffect(() => {
    if (!open || !allDone) return undefined;
    const timer = setTimeout(() => onClose(added), 500);
    return () => clearTimeout(timer);
  }, [open, allDone, added, onClose]);

  // Klaviatura: faqat belgilangan qator uchun.
  useEffect(() => {
    if (!open || active < 0) return undefined;
    function handleKey(event) {
      const row = rows[active];
      if (event.key === '0') {
        event.preventDefault();
        skip(active);
        return;
      }
      const index = Number(event.key) - 1;
      if (Number.isInteger(index) && index >= 0 && index < Math.min(row.items.length, 9)) {
        event.preventDefault();
        pick(active, row.items[index]);
      }
    }
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  });

  const toneFor = useMemo(
    () => ({ added: c.accent, pending: c.warn, notFound: c.danger, skipped: c.textMuted }),
    [c],
  );

  return (
    <Dialog open={open} onClose={() => onClose(added)} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontWeight: 700, pb: 0.5 }}>
        {t('sale.voice.batch.reviewTitle')}
        {transcript && (
          <Typography variant="body2" sx={{ color: c.textMuted, mt: 0.25 }}>
            «{transcript}»
          </Typography>
        )}
        <Typography variant="caption" sx={{ color: c.textMuted, display: 'block', mt: 0.5 }}>
          {t('sale.voice.batch.summary', { added, pending })}
        </Typography>
      </DialogTitle>

      <DialogContent sx={{ pt: 1.5 }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 1.25 }}>
          {rows.map((row, index) => {
            const isActive = index === active;
            const notFound = row.status === 'not_found';
            const tone =
              row.state === 'added'
                ? toneFor.added
                : row.state === 'skipped'
                  ? toneFor.skipped
                  : notFound
                    ? toneFor.notFound
                    : toneFor.pending;

            return (
              <Box
                key={`${index}-${row.text}`}
                sx={{
                  p: 1.25,
                  borderRadius: '12px',
                  border: `1px solid ${isActive ? tone : `${tone}55`}`,
                  bgcolor: `${tone}${row.state === 'added' ? '14' : '0A'}`,
                  opacity: row.state === 'skipped' ? 0.55 : 1,
                  transition: 'border-color .15s ease, background-color .15s ease',
                  animation: `fadeInUp .2s ease ${index * 0.04}s both`,
                }}
              >
                {/* Sarlavha: holat, aytilgan ibora, miqdor */}
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, minWidth: 0 }}>
                  {row.state === 'added' && <CheckCircleRounded sx={{ color: tone, fontSize: 20 }} />}
                  {row.state !== 'added' && notFound && <SearchOffRounded sx={{ color: tone, fontSize: 20 }} />}
                  {row.state !== 'added' && !notFound && <HelpOutlineRounded sx={{ color: tone, fontSize: 20 }} />}

                  <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                    <Typography sx={{ fontWeight: 600, fontSize: '0.9rem' }} noWrap>
                      {row.state === 'added'
                        ? `${row.picked.name} × ${fmtQty(fitQty(row.qty, row.picked))}`
                        : `«${row.text}»`}
                    </Typography>
                    <Typography variant="caption" sx={{ color: c.textMuted, display: 'block' }} noWrap>
                      {row.state === 'added' && `«${row.text}»`}
                      {row.state === 'pending' && !notFound && t('sale.voice.batch.choose')}
                      {row.state === 'pending' && notFound && t('sale.voice.batch.notFound')}
                      {row.state === 'skipped' && t('sale.voice.batch.skipped')}
                    </Typography>
                  </Box>

                  {/* Tanlanadigan narsa bo'lmasa, miqdor ham kerak emas. */}
                  {row.state === 'pending' && row.items.length > 0 && (
                    <Box sx={{ display: 'flex', alignItems: 'center', flexShrink: 0 }}>
                      <IconButton
                        size="small"
                        aria-label="−"
                        onClick={() => update(index, { qty: row.qty > 1 ? row.qty - 1 : row.qty })}
                      >
                        <RemoveRounded fontSize="small" />
                      </IconButton>
                      <Typography className="num" sx={{ fontWeight: 700, minWidth: 28, textAlign: 'center' }}>
                        {fmtQty(row.qty)}
                      </Typography>
                      <IconButton size="small" aria-label="+" onClick={() => update(index, { qty: row.qty + 1 })}>
                        <AddRounded fontSize="small" />
                      </IconButton>
                    </Box>
                  )}
                  {row.state === 'added' && (
                    <Chip
                      size="small"
                      label={t('sale.voice.batch.addedOne')}
                      sx={{ height: 20, fontSize: '0.68rem', bgcolor: `${tone}22`, color: tone }}
                    />
                  )}
                </Box>

                {/* Variantlar — bitta bosish bilan savatga */}
                {row.state === 'pending' && (
                  <Box sx={{ mt: 1, display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 0.75 }}>
                    {notFound && row.items.length > 0 && (
                      <Typography variant="caption" sx={{ color: c.textMuted }}>
                        {t('sale.voice.batch.maybe')}
                      </Typography>
                    )}
                    {row.items.map((item, i) => (
                      <Box
                        key={item.id}
                        role="button"
                        tabIndex={0}
                        onClick={() => pick(index, item)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') pick(index, item);
                        }}
                        sx={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: 1,
                          px: 1,
                          py: 0.75,
                          borderRadius: '10px',
                          border: `1px solid ${c.border}`,
                          bgcolor: c.surface,
                          cursor: 'pointer',
                          '&:hover, &:focus-visible': { borderColor: c.accent, outline: 'none' },
                          '&:active': { transform: 'scale(0.99)' },
                        }}
                      >
                        {isActive && i < 9 && (
                          <Box
                            className="num"
                            sx={{
                              width: 22,
                              height: 22,
                              flexShrink: 0,
                              borderRadius: '6px',
                              display: 'grid',
                              placeItems: 'center',
                              fontSize: '0.72rem',
                              fontWeight: 700,
                              bgcolor: c.surfaceAlt,
                              color: c.textMuted,
                            }}
                          >
                            {i + 1}
                          </Box>
                        )}
                        <Typography sx={{ flexGrow: 1, minWidth: 0, fontSize: '0.85rem', fontWeight: 500 }} noWrap>
                          {item.name}
                        </Typography>
                        <Typography className="num" sx={{ fontSize: '0.85rem', fontWeight: 700, flexShrink: 0 }}>
                          {money(item.sale_price)}
                        </Typography>
                        <Typography variant="caption" sx={{ color: c.textMuted, flexShrink: 0, minWidth: 52, textAlign: 'right' }}>
                          {fmtQty(item.stock)} {item.unit}
                        </Typography>
                      </Box>
                    ))}
                    <Button
                      size="small"
                      color="inherit"
                      onClick={() => skip(index)}
                      sx={{ justifySelf: 'start', color: c.textMuted }}
                    >
                      {t('sale.voice.batch.skip')}
                      {isActive && ' (0)'}
                    </Button>
                  </Box>
                )}
              </Box>
            );
          })}
        </Box>
      </DialogContent>

      <DialogActions sx={{ px: 3, pb: 2, justifyContent: 'space-between' }}>
        <Typography variant="caption" sx={{ color: c.textMuted }}>
          {t('sale.voice.batch.keysHint')}
        </Typography>
        <Button variant="contained" onClick={() => onClose(added)}>
          {t('sale.voice.batch.done')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
