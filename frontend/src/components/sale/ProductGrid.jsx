/**
 * Kassadagi tovarlar gridi.
 *
 * Kartochka — bitta katta tugma: kassir uni barmoq bilan bosadi va
 * tovar savatga tushadi. Kartochkada faqat uchta narsa bor — nom,
 * narx va qoldiq — chunki tanlash paytida boshqa hech narsa kerak emas.
 */
import { Box, Chip, Skeleton, Typography, useTheme } from '@mui/material';
import { StarRounded } from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import EmptyState from '../common/EmptyState';
import { money, qty as fmtQty } from '../../utils/format';
import { colorForName } from '../../theme';

export default function ProductGrid({ products, loading, currency, lowThreshold, onPick }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;

  if (loading) {
    return (
      <Box sx={gridSx}>
        {Array.from({ length: 12 }).map((_, i) => (
          <Skeleton key={i} variant="rounded" height={104} sx={{ borderRadius: '14px' }} />
        ))}
      </Box>
    );
  }

  if (products.length === 0) {
    return <EmptyState title={t('product.empty')} hint={t('sale.emptyCartHint')} />;
  }

  return (
    <Box sx={gridSx}>
      {products.map((p) => {
        const stock = Number(p.stock);
        const out = stock <= 0;
        const low = !out && stock <= lowThreshold;
        const tone = colorForName(p.name);

        return (
          <Box
            key={p.id}
            role="button"
            tabIndex={0}
            onClick={() => onPick(p)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onPick(p);
              }
            }}
            sx={{
              position: 'relative',
              p: 1.5,
              borderRadius: '14px',
              bgcolor: c.surface,
              border: `1px solid ${c.border}`,
              cursor: 'pointer',
              userSelect: 'none',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              minHeight: 104,
              transition: 'transform .08s ease, border-color .15s ease',
              // Bosilganda kartochka bir oz "cho'kadi" — bu bosish
              // ro'yxatga olinganini darhol bildiradi, javob
              // serverdan kelishini kutmasdan.
              '&:active': { transform: 'scale(0.97)' },
              '&:hover': { borderColor: `${tone}88` },
              // Qoldig'i yo'q tovarni SOTISH mumkin (do'kon sozlamasi
              // ruxsat bersa), shuning uchun bloklanmaydi — faqat
              // ko'rinishi so'niq bo'ladi.
              opacity: out ? 0.55 : 1,
            }}
          >
            {p.is_favorite && (
              <StarRounded
                sx={{ position: 'absolute', top: 8, right: 8, fontSize: 16, color: c.warn }}
              />
            )}

            <Typography
              sx={{
                fontWeight: 600,
                fontSize: '0.85rem',
                lineHeight: 1.3,
                // Uzun nom kartochkani cho'zib yubormasligi kerak:
                // grid qatorlari bir xil balandlikda tursin.
                display: '-webkit-box',
                WebkitLineClamp: 2,
                WebkitBoxOrient: 'vertical',
                overflow: 'hidden',
                pr: p.is_favorite ? 2 : 0,
              }}
            >
              {p.name}
            </Typography>

            <Box sx={{ display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between', gap: 1, mt: 1 }}>
              <Typography className="num" sx={{ fontWeight: 700, fontSize: '0.95rem', color: tone }}>
                {money(p.sale_price)}
              </Typography>
              <Chip
                size="small"
                label={`${fmtQty(stock)} ${p.unit}`}
                sx={{
                  height: 20,
                  fontSize: '0.68rem',
                  bgcolor: out ? `${c.danger}22` : low ? `${c.warn}22` : `${c.border}80`,
                  color: out ? c.danger : low ? c.warn : c.textMuted,
                  '& .MuiChip-label': { px: 0.75 },
                }}
              />
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}

// Avtomatik ustunlar: keng ekranda ko'proq, telefonda ikkita.
// `auto-fill` + `minmax` media so'rovlarsiz ishlaydi va har qanday
// oraliq kenglikda bo'sh joy qoldirmaydi.
const gridSx = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fill, minmax(148px, 1fr))',
  gap: 1.25,
  pb: 1,
};
