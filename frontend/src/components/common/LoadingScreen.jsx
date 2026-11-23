import { Box, CircularProgress, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';

/** To'liq ekranli yuklash indikatori — ilova ishga tushayotganda. */
export default function LoadingScreen({ text }) {
  const { t } = useTranslation();

  return (
    <Box
      sx={{
        minHeight: '60vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 2,
      }}
    >
      <CircularProgress size={34} thickness={4} />
      <Typography variant="body2" color="text.secondary">
        {text || t('common.loading')}
      </Typography>
    </Box>
  );
}
