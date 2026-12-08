/**
 * Yorliqli sahifa: bir-biriga bog'liq bo'limlarni bitta menyu bandiga
 * jamlaydi (masalan, Tovarlar + Kategoriyalar + Yorliqlar + Import).
 *
 * Faol yorliq `?tab=` parametrida saqlanadi — havolani ulashish va
 * brauzerdagi "orqaga" tugmasi to'g'ri ishlashi uchun. Birinchi yorliq
 * uchun parametr yozilmaydi: `/products` toza manzil bo'lib qoladi.
 *
 * Ruxsati yo'q yorliq KO'RSATILMAYDI. So'ralgan yorliqqa ruxsat bo'lmasa,
 * ruxsat bor birinchi yorliq ochiladi. Faqat bitta yorliq qolsa, yorliqlar
 * qatori umuman chizilmaydi — bitta tugmali panel ma'nosiz.
 */
import { Suspense } from 'react';
import { Box, Tab, Tabs, useTheme } from '@mui/material';
import { useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import LoadingScreen from './LoadingScreen';
import useAuthStore from '../../store/authStore';

/**
 * @param {{ tabs: Array<{ key: string, labelKey: string, element: JSX.Element, perm?: string[] | null }> }} props
 */
export default function TabbedPage({ tabs }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;
  const canAny = useAuthStore((s) => s.canAny);
  const [params, setParams] = useSearchParams();

  const visible = tabs.filter((tab) => !tab.perm || canAny(...tab.perm));
  if (visible.length === 0) return null;

  const requested = params.get('tab');
  const active = visible.find((tab) => tab.key === requested) || visible[0];

  const handleChange = (_, key) => {
    // Yorliq almashganda boshqa parametrlar (masalan, `receipt`) tashlab
    // yuboriladi: ular faqat o'zi tegishli yorliq uchun ma'noli.
    setParams(key === visible[0].key ? {} : { tab: key });
  };

  return (
    <Box>
      {visible.length > 1 && (
        <Tabs
          value={active.key}
          onChange={handleChange}
          variant="scrollable"
          scrollButtons="auto"
          allowScrollButtonsMobile
          sx={{
            mb: 2.5,
            minHeight: 40,
            borderBottom: `1px solid ${c.border}`,
            '& .MuiTabs-indicator': { bgcolor: c.accent, height: 3, borderRadius: '3px 3px 0 0' },
            '& .MuiTab-root': {
              minHeight: 40,
              px: 2,
              textTransform: 'none',
              fontSize: '0.9rem',
              fontWeight: 600,
              color: c.textMuted,
            },
            '& .MuiTab-root.Mui-selected': { color: c.text },
          }}
        >
          {visible.map((tab) => (
            <Tab key={tab.key} value={tab.key} label={t(tab.labelKey)} disableRipple />
          ))}
        </Tabs>
      )}

      {/* Yorliqlar `lazy` yuklanadi: Suspense shu yerda turadi, aks holda
          yorliq almashganda yorliqlar qatori ham yo'qolib qolardi. */}
      <Suspense fallback={<LoadingScreen />}>
        <Box key={active.key}>{active.element}</Box>
      </Suspense>
    </Box>
  );
}
