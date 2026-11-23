/**
 * Ombor POS dizayn tizimi.
 *
 * Uchta mavzu: `dark` (asosiy), `light` va `midnight` (to'liq qora —
 * OLED ekranli planshetlar uchun, kassa tunda ham ochiq turadi).
 *
 * Rang tanlovi ataylab: asos — sovuq ko'kimtir-kulrang, urg'u — smaragd
 * yashil. Kassada eng ko'p bosiladigan tugma «To'lash», va u ekrandagi
 * eng yorqin element bo'lishi kerak, qolgan hamma narsa esa fonga
 * chekinishi. Qizil FAQAT xato va kamomad uchun qoldirilgan — agar u
 * bezakda ishlatilsa, haqiqiy ogohlantirish ko'zga tashlanmay qoladi.
 */
import { createTheme } from '@mui/material/styles';

// --- Rang palitrasi ----------------------------------------------------------
const palettes = {
  dark: {
    mode: 'dark',
    bg: '#0B0E14', // sahifa foni
    surface: '#151A23', // kartochka
    surfaceAlt: '#1D242F', // ustidagi qatlam (modal, menyu)
    border: '#2A3441',
    text: '#E8ECF2',
    textMuted: '#8A94A6',
    accent: '#10B981', // smaragd — asosiy amal
    accentHover: '#059669',
    info: '#38BDF8',
    warn: '#F59E0B',
    danger: '#F43F5E',
    violet: '#A78BFA',
  },
  midnight: {
    mode: 'dark',
    bg: '#000000',
    surface: '#0C0C0E',
    surfaceAlt: '#16161A',
    border: '#26262C',
    text: '#F0F0F2',
    textMuted: '#85858F',
    accent: '#10B981',
    accentHover: '#059669',
    info: '#38BDF8',
    warn: '#F59E0B',
    danger: '#F43F5E',
    violet: '#A78BFA',
  },
  light: {
    mode: 'light',
    bg: '#F5F6F8',
    surface: '#FFFFFF',
    surfaceAlt: '#EEF1F5',
    border: '#DCE1E8',
    text: '#111827',
    textMuted: '#667085',
    accent: '#059669',
    accentHover: '#047857',
    info: '#0284C7',
    warn: '#D97706',
    danger: '#E11D48',
    violet: '#7C3AED',
  },
};

export const THEMES = Object.keys(palettes);

// Kassa gridi va kategoriya chiplari uchun ranglar. Palitradan mustaqil:
// bu ranglar mavzu almashganda ham bir xil qolishi kerak, aks holda
// sotuvchi "yashil chip — ichimliklar" degan odatini yo'qotadi.
export const CATEGORY_COLORS = [
  '#10B981', '#38BDF8', '#A78BFA', '#F59E0B', '#F43F5E',
  '#22D3EE', '#FB923C', '#4ADE80', '#818CF8', '#E879F9',
];

/**
 * Kategoriya nomidan barqaror rang tanlaydi.
 *
 * Tasodifiy emas, xeshdan: sahifa har yangilanganda kategoriya rangi
 * o'zgarib turmasligi kerak — sotuvchi rangga qarab topadi.
 */
export function colorForName(name) {
  let hash = 0;
  for (let i = 0; i < (name || '').length; i += 1) {
    hash = (hash * 31 + name.charCodeAt(i)) | 0;
  }
  return CATEGORY_COLORS[Math.abs(hash) % CATEGORY_COLORS.length];
}

export function buildTheme(themeName = 'dark') {
  const c = palettes[themeName] || palettes.dark;
  const isDark = c.mode === 'dark';

  return createTheme({
    palette: {
      mode: c.mode,
      primary: { main: c.accent, dark: c.accentHover, contrastText: '#03150E' },
      secondary: { main: c.violet },
      info: { main: c.info },
      warning: { main: c.warn },
      error: { main: c.danger },
      success: { main: c.accent },
      background: { default: c.bg, paper: c.surface },
      text: { primary: c.text, secondary: c.textMuted },
      divider: c.border,
      // MUI palitrasiga kirmaydigan, lekin butun ilovada kerak bo'ladigan
      // qiymatlar. `theme.custom.*` orqali olinadi.
      custom: c,
    },

    shape: { borderRadius: 14 },

    typography: {
      fontFamily: '"Inter", "Segoe UI", system-ui, -apple-system, sans-serif',
      // Kassada raqamlar ustma-ust turadi (savat, chek, hisobot), va
      // tabular-nums bo'lmasa ular "sakrab" ko'rinadi.
      fontSize: 14,
      h1: { fontSize: '1.75rem', fontWeight: 700, letterSpacing: '-0.02em' },
      h2: { fontSize: '1.4rem', fontWeight: 700, letterSpacing: '-0.01em' },
      h3: { fontSize: '1.15rem', fontWeight: 600 },
      h4: { fontSize: '1rem', fontWeight: 600 },
      button: { textTransform: 'none', fontWeight: 600, letterSpacing: 0 },
      caption: { color: c.textMuted },
    },

    components: {
      MuiCssBaseline: {
        styleOverrides: {
          ':root': {
            colorScheme: c.mode,
          },
          body: {
            backgroundColor: c.bg,
            color: c.text,
          },
          // Pul va miqdorlar bir xil kenglikda tursin.
          '.num': {
            fontVariantNumeric: 'tabular-nums',
            fontFeatureSettings: '"tnum"',
          },
          // Ingichka, fonga singib ketadigan skrollbar — kassa
          // ekranida keng kulrang chiziq ortiqcha e'tibor tortadi.
          '*::-webkit-scrollbar': { width: 10, height: 10 },
          '*::-webkit-scrollbar-track': { background: 'transparent' },
          '*::-webkit-scrollbar-thumb': {
            background: c.border,
            borderRadius: 8,
            border: `2px solid ${c.bg}`,
          },
          '*::-webkit-scrollbar-thumb:hover': { background: c.textMuted },
        },
      },

      MuiPaper: {
        defaultProps: { elevation: 0 },
        styleOverrides: {
          root: {
            backgroundImage: 'none',
            border: `1px solid ${c.border}`,
          },
        },
      },

      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: {
          root: {
            borderRadius: 12,
            paddingInline: 18,
            // Kassada tugmalar barmoq bilan bosiladi — 44px Apple va
            // Google tavsiya qiladigan eng kichik qulay o'lcham.
            minHeight: 44,
          },
          sizeLarge: { minHeight: 54, fontSize: '1.05rem' },
          sizeSmall: { minHeight: 36, paddingInline: 12 },
          containedPrimary: {
            // Asosiy amal ekrandagi eng yorqin element bo'lishi kerak.
            boxShadow: isDark
              ? `0 0 0 1px ${c.accent}33, 0 8px 24px -8px ${c.accent}66`
              : 'none',
          },
        },
      },

      MuiTextField: {
        defaultProps: { size: 'medium', variant: 'outlined' },
      },

      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            borderRadius: 12,
            backgroundColor: isDark ? c.surfaceAlt : c.surface,
            '& fieldset': { borderColor: c.border },
            '&:hover fieldset': { borderColor: c.textMuted },
          },
          input: {
            // Mobil Safari 16px dan kichik shriftda maydonga bosilganda
            // sahifani kattalashtiradi — kassada bu juda bezovta qiladi.
            fontSize: 16,
          },
        },
      },

      MuiChip: {
        styleOverrides: {
          root: { borderRadius: 10, fontWeight: 600 },
        },
      },

      MuiTableCell: {
        styleOverrides: {
          root: { borderColor: c.border },
          head: {
            color: c.textMuted,
            fontWeight: 600,
            fontSize: '0.8rem',
            textTransform: 'uppercase',
            letterSpacing: '0.04em',
            backgroundColor: isDark ? c.surfaceAlt : c.surfaceAlt,
          },
        },
      },

      MuiDialog: {
        styleOverrides: {
          paper: {
            backgroundColor: c.surfaceAlt,
            borderRadius: 18,
            border: `1px solid ${c.border}`,
          },
        },
      },

      MuiTooltip: {
        styleOverrides: {
          tooltip: {
            backgroundColor: c.surfaceAlt,
            border: `1px solid ${c.border}`,
            color: c.text,
            fontSize: '0.8rem',
          },
        },
      },

      MuiTab: {
        styleOverrides: {
          root: { textTransform: 'none', fontWeight: 600, minHeight: 46 },
        },
      },
    },
  });
}
