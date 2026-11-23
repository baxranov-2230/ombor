/**
 * Ovozli kiritishning umumiy ko'rinishi: mikrofon tugmasi va holat paneli.
 *
 * Bittalik qidiruv (`VoiceSearch`) ham, ro'yxatni aytish (`VoiceBatch`)
 * ham shularni ishlatadi — kassir ikkala rejimda bir xil signallarni
 * ko'radi: qizil pulsatsiya — tinglayapti, aylana — qidiryapti, yashil
 * belgi — qo'shildi, silkinish — xato.
 */
import {
  Box,
  CircularProgress,
  Fade,
  IconButton,
  Paper,
  Popper,
  Tooltip,
  Typography,
  useTheme,
} from '@mui/material';
import { CheckRounded, ErrorOutlineRounded } from '@mui/icons-material';
import { keyframes } from '@emotion/react';

import { speechSupported } from '../../utils/useSpeechRecognition';

/** Dona tovarga kasr miqdor tushmasin: «bir yarim ruchka» → 2. */
export function fitQty(quantity, product) {
  const n = Number(quantity) || 1;
  return product.allow_fractional ? n : Math.max(1, Math.round(n));
}

const ring = keyframes`
  0%   { box-shadow: 0 0 0 0 var(--ring); }
  70%  { box-shadow: 0 0 0 10px transparent; }
  100% { box-shadow: 0 0 0 0 transparent; }
`;
const bar = keyframes`
  0%, 100% { transform: scaleY(0.3); }
  50%      { transform: scaleY(1); }
`;
const shake = keyframes`
  0%, 100% { transform: translateX(0); }
  25%      { transform: translateX(-3px); }
  75%      { transform: translateX(3px); }
`;

function useTone(status) {
  const c = useTheme().palette.custom;
  return {
    idle: c.textMuted,
    listening: c.danger,
    processing: c.accent,
    success: c.accent,
    error: c.danger,
  }[status];
}

/**
 * Mikrofon tugmasi. `idleIcon` / `activeIcon` — rejimga qarab (oddiy
 * mikrofon yoki ro'yxat belgisi), qolgan holatlar umumiy.
 */
export function MicButton({ status, label, tooltip, idleIcon, activeIcon, pressed, onClick }) {
  const c = useTheme().palette.custom;
  const tone = useTone(status);

  const icon = {
    idle: idleIcon,
    listening: activeIcon,
    processing: activeIcon,
    success: <CheckRounded fontSize="small" />,
    error: <ErrorOutlineRounded fontSize="small" />,
  }[status];

  return (
    // Faqat bo'sh holatda: aks holda tooltip holat panelini yopib qo'yadi.
    <Tooltip title={status !== 'idle' ? '' : tooltip}>
      <Box sx={{ position: 'relative', display: 'inline-flex' }}>
        <IconButton
          size="small"
          aria-label={label}
          aria-pressed={pressed}
          onClick={onClick}
          sx={{
            '--ring': `${c.danger}88`,
            width: 34,
            height: 34,
            color: status === 'idle' ? tone : '#fff',
            bgcolor: status === 'idle' || status === 'processing' ? 'transparent' : tone,
            opacity: speechSupported ? 1 : 0.5,
            transition: 'background-color .15s ease, color .15s ease',
            animation:
              status === 'listening'
                ? `${ring} 1.4s ease-out infinite`
                : status === 'error'
                  ? `${shake} .3s ease 2`
                  : 'none',
            '&:hover': { bgcolor: status === 'idle' ? `${c.border}80` : tone },
          }}
        >
          {icon}
        </IconButton>
        {status === 'processing' && (
          <CircularProgress
            size={34}
            thickness={3}
            sx={{ position: 'absolute', inset: 0, color: c.accent, pointerEvents: 'none' }}
          />
        )}
      </Box>
    </Tooltip>
  );
}

/**
 * Holat paneli — qidiruv satri ostida: kassir nima eshitilganini va
 * nima bo'layotganini ko'radi. `detailNoWrap` — qidirish paytida uzun
 * matn panelni cho'zmasin.
 */
export function VoiceStatusPopper({ anchorEl, status, title, detail, detailNoWrap, footer }) {
  const theme = useTheme();
  const c = theme.palette.custom;
  const tone = useTone(status);

  return (
    <Popper
      open={status !== 'idle'}
      anchorEl={anchorEl}
      placement="bottom-end"
      transition
      sx={{ zIndex: theme.zIndex.tooltip }}
      modifiers={[{ name: 'offset', options: { offset: [8, 14] } }]}
    >
      {({ TransitionProps }) => (
        <Fade {...TransitionProps} timeout={150}>
          <Paper
            role="status"
            aria-live="polite"
            sx={{
              minWidth: 240,
              maxWidth: 380,
              p: 1.5,
              borderRadius: '14px',
              bgcolor: c.surfaceAlt,
              border: `1px solid ${tone}55`,
              display: 'flex',
              alignItems: 'center',
              gap: 1.25,
            }}
          >
            {status === 'listening' && (
              <Box sx={{ display: 'flex', alignItems: 'center', gap: '3px', height: 22, flexShrink: 0 }}>
                {[0, 0.15, 0.3, 0.45].map((delay) => (
                  <Box
                    key={delay}
                    sx={{
                      width: 4,
                      height: '100%',
                      borderRadius: 2,
                      bgcolor: c.danger,
                      transformOrigin: 'center',
                      animation: `${bar} .9s ease-in-out ${delay}s infinite`,
                    }}
                  />
                ))}
              </Box>
            )}
            {status === 'processing' && <CircularProgress size={18} sx={{ color: c.accent, flexShrink: 0 }} />}
            {status === 'success' && <CheckRounded sx={{ color: c.accent, flexShrink: 0 }} />}
            {status === 'error' && <ErrorOutlineRounded sx={{ color: c.danger, flexShrink: 0 }} />}

            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>
                {title}
              </Typography>
              {detail && (
                <Typography variant="caption" sx={{ color: c.textMuted, display: 'block' }} noWrap={detailNoWrap}>
                  {detail}
                </Typography>
              )}
              {footer && (
                <Typography variant="caption" sx={{ color: c.textMuted, display: 'block', opacity: 0.75, mt: 0.25 }}>
                  {footer}
                </Typography>
              )}
            </Box>
          </Paper>
        </Fade>
      )}
    </Popper>
  );
}
