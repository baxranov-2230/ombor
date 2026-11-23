/**
 * Ovozli qidiruvda bir nechta o'xshash tovar topilganda — tezkor tanlash.
 *
 * Kassir qo'lida tovar bo'ladi, shuning uchun tanlash bitta harakat:
 * raqam tugmasi (1–9) yoki bosish. Miqdor ovozdan olingan («uchta»),
 * lekin shu yerda tuzatsa bo'ladi — qaytadan aytib o'tirmasdan.
 */
import { useEffect, useState } from 'react';
import {
  Box,
  Chip,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
  Typography,
  useTheme,
} from '@mui/material';
import { AddRounded, RemoveRounded } from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import { money, qty as fmtQty } from '../../utils/format';

export default function VoicePickDialog({ open, transcript, items, quantity, onPick, onClose }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;

  const [count, setCount] = useState(1);

  useEffect(() => {
    if (open) setCount(Number(quantity) || 1);
  }, [open, quantity]);

  // Raqam tugmalari: 1 — birinchi tovar, 2 — ikkinchisi ...
  useEffect(() => {
    if (!open) return undefined;
    function handleKey(event) {
      const index = Number(event.key) - 1;
      if (Number.isInteger(index) && index >= 0 && index < Math.min(items.length, 9)) {
        event.preventDefault();
        onPick(items[index], count);
      } else if (event.key === '+' || event.key === 'ArrowUp') {
        event.preventDefault();
        setCount((n) => n + 1);
      } else if (event.key === '-' || event.key === 'ArrowDown') {
        event.preventDefault();
        setCount((n) => Math.max(1, n - 1));
      }
    }
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [open, items, count, onPick]);

  return (
    <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle sx={{ fontWeight: 700, pb: 0.5 }}>
        {t('sale.voice.chooseTitle')}
        {transcript && (
          <Typography variant="body2" sx={{ color: c.textMuted, mt: 0.25 }} noWrap>
            «{transcript}»
          </Typography>
        )}
      </DialogTitle>

      <DialogContent sx={{ pt: 1.5 }}>
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            mb: 1.5,
            p: 1,
            pl: 1.5,
            borderRadius: '12px',
            bgcolor: c.surfaceAlt,
          }}
        >
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            {t('sale.qty')}
          </Typography>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
            <IconButton size="small" onClick={() => setCount((n) => Math.max(1, n - 1))}>
              <RemoveRounded fontSize="small" />
            </IconButton>
            <Typography className="num" sx={{ fontWeight: 700, minWidth: 32, textAlign: 'center' }}>
              {fmtQty(count)}
            </Typography>
            <IconButton size="small" onClick={() => setCount((n) => n + 1)}>
              <AddRounded fontSize="small" />
            </IconButton>
          </Box>
        </Box>

        {/* `minmax(0, 1fr)`: aks holda uzun tasnif (noWrap) ustunni
            cho'zib, qatorni dialogdan tashqariga chiqarib yuboradi. */}
        <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 1 }}>
          {items.map((item, index) => {
            const stock = Number(item.stock);
            return (
              <Box
                key={item.id}
                role="button"
                tabIndex={0}
                onClick={() => onPick(item, count)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') onPick(item, count);
                }}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 1.25,
                  p: 1.25,
                  borderRadius: '12px',
                  border: `1px solid ${index === 0 ? `${c.accent}66` : c.border}`,
                  bgcolor: index === 0 ? `${c.accent}10` : c.surface,
                  cursor: 'pointer',
                  transition: 'border-color .15s ease, transform .08s ease',
                  '&:hover, &:focus-visible': { borderColor: c.accent, outline: 'none' },
                  '&:active': { transform: 'scale(0.98)' },
                  animation: `fadeInUp .2s ease ${index * 0.03}s both`,
                }}
              >
                {index < 9 && (
                  <Box
                    className="num"
                    sx={{
                      width: 26,
                      height: 26,
                      flexShrink: 0,
                      borderRadius: '8px',
                      display: 'grid',
                      placeItems: 'center',
                      fontSize: '0.8rem',
                      fontWeight: 700,
                      bgcolor: c.surfaceAlt,
                      color: c.textMuted,
                    }}
                  >
                    {index + 1}
                  </Box>
                )}
                <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                  <Typography sx={{ fontWeight: 600, fontSize: '0.9rem' }} noWrap>
                    {item.name}
                  </Typography>
                  {item.search_keywords && (
                    <Typography variant="caption" sx={{ color: c.textMuted, display: 'block' }} noWrap>
                      {item.search_keywords}
                    </Typography>
                  )}
                </Box>
                <Box sx={{ textAlign: 'right', flexShrink: 0 }}>
                  <Typography className="num" sx={{ fontWeight: 700, fontSize: '0.9rem' }}>
                    {money(item.sale_price)}
                  </Typography>
                  <Chip
                    size="small"
                    label={`${fmtQty(stock)} ${item.unit}`}
                    sx={{
                      height: 18,
                      fontSize: '0.65rem',
                      bgcolor: stock <= 0 ? `${c.danger}22` : `${c.border}80`,
                      color: stock <= 0 ? c.danger : c.textMuted,
                      '& .MuiChip-label': { px: 0.75 },
                    }}
                  />
                </Box>
              </Box>
            );
          })}
        </Box>

        <Typography variant="caption" sx={{ display: 'block', textAlign: 'center', color: c.textMuted, mt: 1.5 }}>
          {t('sale.voice.chooseHint')}
        </Typography>
      </DialogContent>
    </Dialog>
  );
}
