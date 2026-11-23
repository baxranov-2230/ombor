import { Box, Button, Typography } from '@mui/material';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

export default function NotFoundPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <Box
      sx={{
        minHeight: '60vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 2,
        textAlign: 'center',
      }}
    >
      <Typography sx={{ fontSize: '4rem', fontWeight: 800, opacity: 0.25 }}>404</Typography>
      <Typography variant="h2">{t('common.notFound')}</Typography>
      <Button variant="contained" onClick={() => navigate('/')}>
        {t('common.goHome')}
      </Button>
    </Box>
  );
}
