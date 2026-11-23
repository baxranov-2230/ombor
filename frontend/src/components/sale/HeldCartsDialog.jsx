/**
 * Chetga qo'yilgan savatlar.
 *
 * Har bir yozuvda tarkibning qisqacha ro'yxati ko'rsatiladi: kassir
 * "bu qaysi mijozning savati edi?" degan savolga ochmasdan javob
 * topishi kerak.
 */
import {
  Box,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
  Paper,
  Typography,
  useTheme,
} from '@mui/material';
import { DeleteOutlineRounded, PlayArrowRounded } from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import EmptyState from '../common/EmptyState';
import { formatTime, money } from '../../utils/format';

export default function HeldCartsDialog({ open, carts, onClose, onResume, onDrop }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontWeight: 700 }}>{t('sale.held')}</DialogTitle>
      <DialogContent>
        {carts.length === 0 ? (
          <EmptyState title={t('common.empty')} hint={t('sale.hold')} />
        ) : (
          <Box sx={{ display: 'grid', gap: 1.25, pb: 1 }}>
            {carts.map((entry) => (
              <Paper key={entry.id} sx={{ p: 1.75, borderRadius: '14px', bgcolor: c.surfaceAlt }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 0.75 }}>
                  <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                    <Typography sx={{ fontWeight: 600 }} noWrap>
                      {entry.label || entry.customer_name || `#${entry.id}`}
                    </Typography>
                    <Typography variant="caption">
                      {formatTime(entry.created_at)}
                      {entry.created_by_name && ` · ${entry.created_by_name}`}
                      {` · ${entry.items.length} ta`}
                    </Typography>
                  </Box>
                  <Typography className="num" sx={{ fontWeight: 700, color: c.accent }}>
                    {money(entry.total)}
                  </Typography>
                </Box>

                <Typography variant="caption" sx={{ display: 'block', mb: 1.25, opacity: 0.8 }} noWrap>
                  {entry.items.map((i) => i.name).join(', ')}
                </Typography>

                <Box sx={{ display: 'flex', gap: 1 }}>
                  <Button
                    size="small"
                    variant="contained"
                    startIcon={<PlayArrowRounded />}
                    onClick={() => onResume(entry)}
                    sx={{ flexGrow: 1 }}
                  >
                    {t('sale.resume')}
                  </Button>
                  <IconButton size="small" onClick={() => onDrop(entry.id)} sx={{ color: c.danger }}>
                    <DeleteOutlineRounded fontSize="small" />
                  </IconButton>
                </Box>
              </Paper>
            ))}
          </Box>
        )}
      </DialogContent>
    </Dialog>
  );
}
