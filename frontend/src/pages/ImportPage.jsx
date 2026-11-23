/**
 * Excel'dan tovarlarni yuklash.
 *
 * Ikki bosqich: avval TEKSHIRUV rejimida yuklanadi (`dry_run`) va
 * nima bo'lishi ko'rsatiladi, keyin haqiqiy import. Ming qatorli
 * faylni ko'r-ko'rona yuklash — keyin qo'lda tuzatib chiqish demak.
 */
import { useRef, useState } from 'react';
import {
  Alert, Box, Button, Chip, FormControlLabel, LinearProgress, Paper,
  Switch, Typography, useTheme,
} from '@mui/material';
import {
  CloudUploadOutlined, DownloadOutlined, FileDownloadOutlined, FactCheckOutlined,
} from '@mui/icons-material';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import PageHeader from '../components/common/PageHeader';
import { errorMessage, importApi } from '../api';

export default function ImportPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const fileRef = useRef(null);
  const [file, setFile] = useState(null);
  const [updateExisting, setUpdateExisting] = useState(true);
  const [result, setResult] = useState(null);

  const uploadMutation = useMutation({
    mutationFn: ({ dryRun }) =>
      importApi.upload(file, { update_existing: updateExisting, dry_run: dryRun }),
    onSuccess: (res, variables) => {
      setResult({ ...res, dryRun: variables.dryRun });
      if (!variables.dryRun) {
        toast.success(`${res.created} ta qo'shildi, ${res.updated} ta yangilandi`);
        queryClient.invalidateQueries({ queryKey: ['products'] });
        queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
        setFile(null);
        if (fileRef.current) fileRef.current.value = '';
      }
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  return (
    <Box>
      <PageHeader
        title={t('nav.import')}
        actions={
          <>
            <Button variant="outlined" startIcon={<DownloadOutlined />}
              component="a" href={importApi.templateUrl()} target="_blank" rel="noopener">
              Shablon
            </Button>
            <Button variant="outlined" startIcon={<FileDownloadOutlined />}
              component="a" href={importApi.exportUrl()} target="_blank" rel="noopener">
              {t('common.export')}
            </Button>
          </>
        }
      />

      <Paper sx={{ p: 3, borderRadius: '16px', bgcolor: c.surface, maxWidth: 640 }}>
        <Alert severity="info" sx={{ mb: 2.5, borderRadius: '12px' }}>
          Tovarlar SHTRIX-KOD bo'yicha moslanadi. Kodi mos kelsa — yangilanadi,
          bo'lmasa yangi tovar qo'shiladi. Qoldiq faqat yangi tovarda o'rnatiladi.
        </Alert>

        <Box
          onClick={() => fileRef.current?.click()}
          sx={{
            p: 4, mb: 2, borderRadius: '14px', textAlign: 'center', cursor: 'pointer',
            border: `2px dashed ${file ? c.accent : c.border}`,
            bgcolor: file ? `${c.accent}0A` : 'transparent',
            '&:hover': { borderColor: c.accent },
          }}
        >
          <CloudUploadOutlined sx={{ fontSize: 40, color: file ? c.accent : c.textMuted, mb: 1 }} />
          <Typography sx={{ fontWeight: 600 }}>
            {file ? file.name : 'Excel faylni tanlang (.xlsx)'}
          </Typography>
          {file && (
            <Typography variant="caption">
              {(file.size / 1024).toFixed(0)} KB
            </Typography>
          )}
        </Box>

        <input
          ref={fileRef} type="file" accept=".xlsx,.xlsm" hidden
          onChange={(e) => { setFile(e.target.files?.[0] || null); setResult(null); }}
        />

        <FormControlLabel
          control={<Switch checked={updateExisting} onChange={(e) => setUpdateExisting(e.target.checked)} />}
          label="Mavjud tovarlar yangilansin"
          sx={{ mb: 2, display: 'block' }}
        />

        {uploadMutation.isPending && <LinearProgress sx={{ mb: 2, borderRadius: 2 }} />}

        <Box sx={{ display: 'flex', gap: 1 }}>
          <Button
            variant="outlined" startIcon={<FactCheckOutlined />}
            disabled={!file || uploadMutation.isPending}
            onClick={() => uploadMutation.mutate({ dryRun: true })}
            sx={{ flexGrow: 1 }}
          >
            Tekshirish
          </Button>
          <Button
            variant="contained" startIcon={<CloudUploadOutlined />}
            disabled={!file || uploadMutation.isPending}
            onClick={() => uploadMutation.mutate({ dryRun: false })}
            sx={{ flexGrow: 1 }}
          >
            {t('common.import')}
          </Button>
        </Box>

        {result && (
          <Box sx={{ mt: 2.5, p: 2, borderRadius: '12px', bgcolor: c.surfaceAlt }}>
            <Box sx={{ display: 'flex', gap: 1, mb: 1.5, flexWrap: 'wrap' }}>
              <Chip label={`Qo'shiladi: ${result.created}`}
                sx={{ bgcolor: `${c.accent}1F`, color: c.accent, fontWeight: 600 }} />
              <Chip label={`Yangilanadi: ${result.updated}`}
                sx={{ bgcolor: `${c.info}1F`, color: c.info, fontWeight: 600 }} />
              {result.skipped > 0 && (
                <Chip label={`O'tkazildi: ${result.skipped}`}
                  sx={{ bgcolor: `${c.warn}1F`, color: c.warn, fontWeight: 600 }} />
              )}
            </Box>

            {result.errors?.length > 0 && (
              <Box sx={{ maxHeight: 200, overflowY: 'auto' }}>
                {result.errors.map((err, i) => (
                  <Typography key={i} variant="caption" sx={{ display: 'block', color: c.warn }}>
                    {err}
                  </Typography>
                ))}
              </Box>
            )}
          </Box>
        )}
      </Paper>
    </Box>
  );
}
