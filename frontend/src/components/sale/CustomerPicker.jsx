/**
 * Mijozni tanlash — qidiruv bilan.
 *
 * Ro'yxatda darhol qarz summasi ko'rsatiladi: nasiyaga sotishdan oldin
 * kassir mijozda allaqachon qancha qarz borligini ko'rishi kerak.
 * Yangi mijozni shu yerdan qo'shish mumkin — savdo to'xtab qolmasligi
 * uchun.
 */
import { useState } from 'react';
import {
  Box,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  Divider,
  List,
  ListItemButton,
  TextField,
  Typography,
  useTheme,
} from '@mui/material';
import { PersonAddAltRounded } from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import { customerApi, errorMessage } from '../../api';
import useDebounce from '../../utils/useDebounce';
import { money } from '../../utils/format';

export default function CustomerPicker({ open, onClose, onPick }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const [search, setSearch] = useState('');
  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState('');
  const [newPhone, setNewPhone] = useState('');

  const debounced = useDebounce(search, 300);

  const { data } = useQuery({
    queryKey: ['customers', debounced],
    queryFn: () => customerApi.list({ q: debounced || undefined, size: 30 }),
    enabled: open,
  });

  const createMutation = useMutation({
    mutationFn: () => customerApi.create({ name: newName.trim(), phone: newPhone.trim() || null }),
    onSuccess: (customer) => {
      queryClient.invalidateQueries({ queryKey: ['customers'] });
      setCreating(false);
      setNewName('');
      setNewPhone('');
      onPick(customer);
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  return (
    <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle sx={{ fontWeight: 700 }}>{t('sale.selectCustomer')}</DialogTitle>
      <DialogContent>
        {creating ? (
          <Box sx={{ display: 'grid', gap: 2, pt: 0.5 }}>
            <TextField label={t('common.name')} value={newName} onChange={(e) => setNewName(e.target.value)} autoFocus fullWidth />
            <TextField label={t('common.phone')} value={newPhone} onChange={(e) => setNewPhone(e.target.value)} type="tel" fullWidth />
            <Box sx={{ display: 'flex', gap: 1 }}>
              <Button onClick={() => setCreating(false)} color="inherit" sx={{ flexGrow: 1 }}>
                {t('common.cancel')}
              </Button>
              <Button
                variant="contained"
                onClick={() => createMutation.mutate()}
                disabled={!newName.trim() || createMutation.isPending}
                sx={{ flexGrow: 1 }}
              >
                {t('common.save')}
              </Button>
            </Box>
          </Box>
        ) : (
          <>
            <TextField
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('common.search')}
              fullWidth
              autoFocus
              sx={{ mb: 1.5 }}
            />

            <Button
              fullWidth
              startIcon={<PersonAddAltRounded />}
              onClick={() => setCreating(true)}
              sx={{ justifyContent: 'flex-start', mb: 1 }}
            >
              {t('common.add')}
            </Button>

            <Divider sx={{ borderColor: c.border, mb: 1 }} />

            <List disablePadding sx={{ maxHeight: 340, overflowY: 'auto' }}>
              {/* Mijozsiz sotish — naqd savdoda odatiy hol. */}
              <ListItemButton onClick={() => onPick(null)} sx={{ borderRadius: '10px', mb: 0.5 }}>
                <Typography color="text.secondary">— {t('common.no')} —</Typography>
              </ListItemButton>

              {(data?.items || []).map((customer) => (
                <ListItemButton
                  key={customer.id}
                  onClick={() => onPick(customer)}
                  sx={{ borderRadius: '10px', mb: 0.5, gap: 1 }}
                >
                  <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                    <Typography sx={{ fontWeight: 600 }} noWrap>{customer.name}</Typography>
                    {customer.phone && (
                      <Typography variant="caption">{customer.phone}</Typography>
                    )}
                  </Box>
                  {Number(customer.debt_total) > 0 && (
                    <Typography className="num" variant="body2" sx={{ color: c.warn, fontWeight: 600 }}>
                      {money(customer.debt_total)}
                    </Typography>
                  )}
                </ListItemButton>
              ))}
            </List>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
