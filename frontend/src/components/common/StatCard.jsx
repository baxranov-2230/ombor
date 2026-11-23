import { useEffect, useState } from 'react';
import { Box, Paper, Typography, useTheme } from '@mui/material';
import { TrendingDownRounded, TrendingUpRounded } from '@mui/icons-material';

/**
 * Sonni 0 dan maqsadgacha silliq hisoblash (CountUp animatsiyasi).
 * Wowdash / ApexCharts uslubidagi o'tish effekti.
 */
function AnimatedCounter({ value, duration = 900 }) {
  const str = String(value ?? '0').trim();
  // Son qismi va qo'shimcha so'zlarni ajratib olamiz (masalan: "14 ta" -> 14 va " ta")
  const match = str.match(/^([0-9\s.,]+)(.*)$/);
  const numPart = match ? match[1].replace(/\s/g, '').replace(/,/g, '.') : str;
  const suffix = match ? match[2] : '';
  const target = parseFloat(numPart);
  const isNumeric = !isNaN(target) && isFinite(target);

  const [count, setCount] = useState(() => (isNumeric ? 0 : str));

  useEffect(() => {
    if (!isNumeric) {
      setCount(str);
      return;
    }

    const start = 0;
    const startTime = performance.now();

    const update = (now) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      // easeOutExpo silliq animatsiya
      const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
      const current = start + (target - start) * ease;

      const formatted = Number.isInteger(target)
        ? Math.round(current).toLocaleString('ru-RU')
        : current.toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 2 });

      setCount(`${formatted}${suffix}`);

      if (progress < 1) {
        requestAnimationFrame(update);
      } else {
        const finalFormatted = Number.isInteger(target)
          ? target.toLocaleString('ru-RU')
          : target.toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 2 });
        setCount(`${finalFormatted}${suffix}`);
      }
    };

    const frameId = requestAnimationFrame(update);
    return () => cancelAnimationFrame(frameId);
  }, [str, target, isNumeric, duration, suffix]);

  return <>{count}</>;
}

/**
 * Admina & Wowdash uslubidagi animatsiyali ko'rsatkich kartochkasi.
 */
export default function StatCard({
  label,
  value,
  unit,
  icon,
  color,
  delta,
  deltaLabel,
  compact = false,
  onClick,
  animationDelay = 0,
}) {
  const theme = useTheme();
  const c = theme.palette.custom;
  const tone = color || c.accent;

  const hasDelta = delta !== undefined && delta !== null && Number.isFinite(Number(delta));
  const up = Number(delta) >= 0;

  return (
    <Paper
      onClick={onClick}
      className="animate-fade-up"
      sx={{
        p: compact ? 2 : 2.5,
        borderRadius: '16px',
        bgcolor: c.surface,
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        position: 'relative',
        overflow: 'hidden',
        border: `1px solid ${c.border}`,
        boxShadow: theme.palette.mode === 'dark'
          ? '0 4px 20px 0 rgba(0, 0, 0, 0.25)'
          : '0 2px 12px 0 rgba(11, 14, 20, 0.04)',
        transition: 'all 0.3s cubic-bezier(0.16, 1, 0.3, 1)',
        animationDelay: `${animationDelay}ms`,
        cursor: onClick ? 'pointer' : 'default',
        '&:hover': {
          transform: 'translateY(-4px) scale(1.01)',
          boxShadow: theme.palette.mode === 'dark'
            ? `0 12px 30px 0 ${tone}2A`
            : `0 10px 28px 0 ${tone}22`,
          borderColor: `${tone}66`,
          '& .stat-icon-box': {
            transform: 'scale(1.08) rotate(3deg)',
            bgcolor: `${tone}26`,
          },
        },
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 1.5 }}>
        <Box sx={{ minWidth: 0, flexGrow: 1 }}>
          <Typography
            variant="caption"
            sx={{
              fontWeight: 600,
              letterSpacing: '0.04em',
              textTransform: 'uppercase',
              fontSize: '0.72rem',
              color: c.textMuted,
              display: 'block',
              mb: 0.5,
            }}
          >
            {label}
          </Typography>
          <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75, flexWrap: 'wrap' }}>
            <Typography
              className="num"
              sx={{
                fontWeight: 700,
                fontSize: compact ? '1.35rem' : '1.75rem',
                lineHeight: 1.15,
                color: c.text,
                letterSpacing: '-0.02em',
              }}
            >
              <AnimatedCounter value={value} />
            </Typography>
            {unit && (
              <Typography variant="caption" sx={{ fontSize: '0.8rem', fontWeight: 600, color: c.textMuted }}>
                {unit}
              </Typography>
            )}
          </Box>
        </Box>

        {icon && (
          <Box
            className="stat-icon-box"
            sx={{
              width: compact ? 40 : 48,
              height: compact ? 40 : 48,
              borderRadius: '12px',
              bgcolor: `${tone}1A`,
              color: tone,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
              border: `1px solid ${tone}33`,
              transition: 'all 0.3s cubic-bezier(0.16, 1, 0.3, 1)',
              '& svg': { fontSize: compact ? 22 : 26 },
            }}
          >
            {icon}
          </Box>
        )}
      </Box>

      {hasDelta && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mt: 1.75, flexWrap: 'wrap' }}>
          <Box
            sx={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 0.4,
              px: 1,
              py: 0.25,
              borderRadius: '8px',
              bgcolor: up ? `${c.accent}1F` : `${c.danger}1F`,
              color: up ? c.accent : c.danger,
              fontWeight: 700,
              fontSize: '0.75rem',
              transition: 'transform 0.2s ease',
            }}
            className="num"
          >
            {up ? <TrendingUpRounded sx={{ fontSize: 15 }} /> : <TrendingDownRounded sx={{ fontSize: 15 }} />}
            {up ? '+' : ''}{Number(delta).toFixed(1)}%
          </Box>
          {deltaLabel && (
            <Typography variant="caption" sx={{ fontSize: '0.72rem', color: c.textMuted }}>
              {deltaLabel}
            </Typography>
          )}
        </Box>
      )}
    </Paper>
  );
}
