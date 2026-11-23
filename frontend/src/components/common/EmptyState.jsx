import { Box, Button, Typography, useTheme } from '@mui/material';
import { InboxOutlined } from '@mui/icons-material';

/**
 * Bo'sh ro'yxat.
 *
 * Har doim KEYINGI QADAM taklif qiladi: bo'sh ekran "hammasi
 * buzilganmi?" degan savol tug'diradi, "birinchi tovarni qo'shing"
 * esa nima qilishni aytadi.
 */
export default function EmptyState({ icon, title, hint, action }) {
  const theme = useTheme();
  const c = theme.palette.custom;

  return (
    <Box
      sx={{
        py: 7,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 1.5,
        textAlign: 'center',
      }}
    >
      <Box
        sx={{
          width: 62,
          height: 62,
          borderRadius: '18px',
          display: 'grid',
          placeItems: 'center',
          bgcolor: `${c.border}66`,
          color: c.textMuted,
        }}
      >
        {icon || <InboxOutlined sx={{ fontSize: 30 }} />}
      </Box>
      <Typography variant="h4">{title}</Typography>
      {hint && (
        <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 380 }}>
          {hint}
        </Typography>
      )}
      {action && <Box sx={{ mt: 1 }}>{action}</Box>}
    </Box>
  );
}
