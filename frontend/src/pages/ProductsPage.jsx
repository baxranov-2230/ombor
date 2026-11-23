/**
 * Tovarlar katalogi.
 *
 * Jadval — ro'yxat emas: tovarlar ustunlar bo'yicha (narx, qoldiq,
 * foyda) solishtiriladi, va ro'yxat ko'rinishida buni qilib bo'lmaydi.
 * Telefonda esa jadval kartochkalarga aylanadi.
 */
import { useState } from 'react';
import {
  Box,
  Button,
  Chip,
  IconButton,
  InputAdornment,
  MenuItem,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
  TextField,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import {
  AddRounded,
  DeleteOutlineRounded,
  EditOutlined,
  FileDownloadOutlined,
  Inventory2Outlined,
  SearchRounded,
  StarBorderRounded,
  StarRounded,
} from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import ConfirmDialog from '../components/common/ConfirmDialog';
import EmptyState from '../components/common/EmptyState';
import PageHeader from '../components/common/PageHeader';
import ProductFormDialog from '../components/catalog/ProductFormDialog';
import { categoryApi, errorMessage, importApi, productApi } from '../api';
import { money, qty as fmtQty } from '../utils/format';
import useAuthStore from '../store/authStore';
import useDebounce from '../utils/useDebounce';

const FILTERS = [
  { key: 'all', labelKey: 'common.all' },
  { key: 'favorite', labelKey: 'sale.favorites' },
  { key: 'low', labelKey: 'dashboard.lowStock' },
  { key: 'out', labelKey: 'dashboard.outOfStock' },
];

export default function ProductsPage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'));
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const can = useAuthStore((s) => s.can);
  const store = useAuthStore((s) => s.store);
  const showCost = can('can_view_purchase_price');
  const canEdit = can('can_manage_products') || can('can_edit_product');
  const canAdd = can('can_manage_products') || can('can_add_product');
  const canDelete = can('can_manage_products') || can('can_delete_product');

  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [categoryId, setCategoryId] = useState('');
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(25);
  const [editing, setEditing] = useState(null); // null | {} | product
  const [deleting, setDeleting] = useState(null);

  const debounced = useDebounce(search, 350);

  const { data, isLoading } = useQuery({
    queryKey: ['products', debounced, filter, categoryId, page, size],
    queryFn: () =>
      productApi.list({
        q: debounced || undefined,
        category_id: categoryId || undefined,
        only_favorite: filter === 'favorite' || undefined,
        low_stock: filter === 'low' || undefined,
        out_of_stock: filter === 'out' || undefined,
        // Arxivlangan tovarlar ham ko'rinsin — ular hisobotlarda
        // qatnashadi va ularni qayta faollashtirish kerak bo'lishi
        // mumkin.
        only_active: false,
        page: page + 1,
        size,
      }),
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => categoryApi.list(),
  });

  const favoriteMutation = useMutation({
    mutationFn: (id) => productApi.toggleFavorite(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['products'] });
      queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => productApi.remove(id),
    onSuccess: (res) => {
      toast.success(res.detail);
      setDeleting(null);
      queryClient.invalidateQueries({ queryKey: ['products'] });
      queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const items = data?.items || [];
  const lowThreshold = Number(store?.low_stock_threshold) || 0;

  const stockChip = (p) => {
    const stock = Number(p.stock);
    const out = stock <= 0;
    const low = !out && (p.is_low_stock || stock <= lowThreshold);
    const tone = out ? c.danger : low ? c.warn : c.textMuted;

    return (
      <Chip
        size="small"
        label={`${fmtQty(stock)} ${p.unit}`}
        sx={{
          bgcolor: `${tone}1F`,
          color: tone,
          border: `1px solid ${tone}44`,
          fontWeight: 600,
        }}
      />
    );
  };

  const header = (
    <PageHeader
      title={t('nav.products')}
      subtitle={data ? `${data.total} ${t('common.rows')}` : undefined}
      actions={
        <>
          <Button
            variant="outlined"
            startIcon={<FileDownloadOutlined />}
            component="a"
            href={importApi.exportUrl()}
            // Eksport GET so'rov — brauzer faylni o'zi yuklab oladi.
            // Lekin token sarlavhada yuriydi, shuning uchun bu havola
            // faqat cookie bilan ishlaydigan sxemada to'g'ri ishlaydi;
            // shu sababli yangi oynada ochamiz va serverga so'rov
            // brauzerning o'z seansidan ketadi.
            target="_blank"
            rel="noopener"
          >
            {t('common.export')}
          </Button>
          {canAdd && (
            <Button variant="contained" startIcon={<AddRounded />} onClick={() => setEditing({})}>
              {t('product.add')}
            </Button>
          )}
        </>
      }
    />
  );

  const filters = (
    <Box sx={{ display: 'flex', gap: 1.25, mb: 2, flexWrap: 'wrap' }}>
      <TextField
        value={search}
        onChange={(e) => { setSearch(e.target.value); setPage(0); }}
        placeholder={t('sale.search')}
        size="small"
        sx={{ minWidth: 220, flexGrow: 1, maxWidth: 380 }}
        InputProps={{
          startAdornment: (
            <InputAdornment position="start">
              <SearchRounded fontSize="small" sx={{ color: c.textMuted }} />
            </InputAdornment>
          ),
        }}
      />

      <TextField
        select
        size="small"
        value={categoryId}
        onChange={(e) => { setCategoryId(e.target.value); setPage(0); }}
        sx={{ minWidth: 170 }}
      >
        <MenuItem value="">{t('product.category')}: {t('common.all')}</MenuItem>
        {categories.map((cat) => (
          <MenuItem key={cat.id} value={cat.id}>{cat.name}</MenuItem>
        ))}
      </TextField>

      <Box sx={{ display: 'flex', gap: 0.75 }}>
        {FILTERS.map((f) => (
          <Chip
            key={f.key}
            label={t(f.labelKey)}
            onClick={() => { setFilter(f.key); setPage(0); }}
            sx={{
              cursor: 'pointer',
              bgcolor: filter === f.key ? `${c.accent}26` : c.surface,
              color: filter === f.key ? c.accent : c.textMuted,
              border: `1px solid ${filter === f.key ? `${c.accent}66` : c.border}`,
            }}
          />
        ))}
      </Box>
    </Box>
  );

  if (!isLoading && items.length === 0 && !debounced && filter === 'all' && !categoryId) {
    return (
      <Box>
        {header}
        <EmptyState
          icon={<Inventory2Outlined sx={{ fontSize: 30 }} />}
          title={t('product.empty')}
          hint={t('product.emptyHint')}
          action={
            canAdd && (
              <Button variant="contained" startIcon={<AddRounded />} onClick={() => setEditing({})}>
                {t('product.add')}
              </Button>
            )
          }
        />
        <ProductFormDialog
          open={editing !== null}
          product={editing}
          categories={categories}
          onClose={() => setEditing(null)}
        />
      </Box>
    );
  }

  return (
    <Box>
      {header}
      {filters}

      <Paper sx={{ borderRadius: '16px', bgcolor: c.surface, overflow: 'hidden' }}>
        {isMobile ? (
          // Telefonda jadval o'rniga kartochkalar: sakkizta ustunni
          // gorizontal siljitib o'qish mumkin emas.
          <Box>
            {items.map((p) => (
              <Box
                key={p.id}
                sx={{
                  p: 1.75,
                  borderBottom: `1px solid ${c.border}`,
                  opacity: p.is_active ? 1 : 0.55,
                }}
              >
                <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
                  <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                    <Typography sx={{ fontWeight: 600 }} noWrap>{p.name}</Typography>
                    <Typography variant="caption">
                      {p.category_name || t('product.noCategory')}
                      {p.barcode && ` · ${p.barcode}`}
                    </Typography>
                  </Box>
                  {canEdit && (
                    <IconButton size="small" onClick={() => setEditing(p)}>
                      <EditOutlined fontSize="small" />
                    </IconButton>
                  )}
                </Box>
                <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', mt: 1 }}>
                  <Typography className="num" sx={{ fontWeight: 700, color: c.accent }}>
                    {money(p.sale_price)}
                  </Typography>
                  {showCost && p.cost_price != null && (
                    <Typography variant="caption" className="num">
                      / {money(p.cost_price)}
                    </Typography>
                  )}
                  <Box sx={{ ml: 'auto' }}>{stockChip(p)}</Box>
                </Box>
              </Box>
            ))}
          </Box>
        ) : (
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell width={40} />
                  <TableCell>{t('product.name')}</TableCell>
                  <TableCell>{t('product.category')}</TableCell>
                  <TableCell>{t('product.barcode')}</TableCell>
                  {showCost && <TableCell align="right">{t('product.costPrice')}</TableCell>}
                  <TableCell align="right">{t('product.salePrice')}</TableCell>
                  {showCost && <TableCell align="right">{t('product.profit')}</TableCell>}
                  <TableCell align="center">{t('product.stock')}</TableCell>
                  <TableCell align="right" width={100}>{t('common.actions')}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {items.map((p) => (
                  <TableRow
                    key={p.id}
                    hover
                    sx={{ opacity: p.is_active ? 1 : 0.5 }}
                  >
                    <TableCell>
                      <IconButton
                        size="small"
                        onClick={() => favoriteMutation.mutate(p.id)}
                        sx={{ color: p.is_favorite ? c.warn : c.textMuted }}
                      >
                        {p.is_favorite ? <StarRounded fontSize="small" /> : <StarBorderRounded fontSize="small" />}
                      </IconButton>
                    </TableCell>

                    <TableCell>
                      <Typography sx={{ fontWeight: 600, fontSize: '0.87rem' }}>{p.name}</Typography>
                      {!p.is_active && (
                        <Typography variant="caption" sx={{ color: c.textMuted }}>
                          {t('common.archived')}
                        </Typography>
                      )}
                    </TableCell>

                    <TableCell>
                      <Typography variant="body2" color="text.secondary">
                        {p.category_name || '—'}
                      </Typography>
                    </TableCell>

                    <TableCell>
                      <Typography variant="caption" className="num" sx={{ opacity: 0.8 }}>
                        {p.barcode || '—'}
                      </Typography>
                    </TableCell>

                    {showCost && (
                      <TableCell align="right" className="num">
                        {p.cost_price != null ? money(p.cost_price) : '—'}
                      </TableCell>
                    )}

                    <TableCell align="right" className="num" sx={{ fontWeight: 700 }}>
                      {money(p.sale_price)}
                    </TableCell>

                    {showCost && (
                      <TableCell align="right" className="num">
                        {p.cost_price != null ? (
                          <Typography
                            variant="body2"
                            className="num"
                            sx={{ color: Number(p.sale_price) > Number(p.cost_price) ? c.accent : c.danger }}
                          >
                            {money(Number(p.sale_price) - Number(p.cost_price))}
                          </Typography>
                        ) : '—'}
                      </TableCell>
                    )}

                    <TableCell align="center">{stockChip(p)}</TableCell>

                    <TableCell align="right">
                      {canEdit && (
                        <Tooltip title={t('common.edit')}>
                          <IconButton size="small" onClick={() => setEditing(p)}>
                            <EditOutlined fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      )}
                      {canDelete && (
                        <Tooltip title={t('common.delete')}>
                          <IconButton size="small" onClick={() => setDeleting(p)} sx={{ color: c.danger }}>
                            <DeleteOutlineRounded fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}

        {items.length === 0 && !isLoading && (
          <EmptyState title={t('common.empty')} hint={t('common.reset')} />
        )}

        <TablePagination
          component="div"
          count={data?.total || 0}
          page={page}
          onPageChange={(_, p) => setPage(p)}
          rowsPerPage={size}
          onRowsPerPageChange={(e) => { setSize(Number(e.target.value)); setPage(0); }}
          rowsPerPageOptions={[25, 50, 100]}
          labelRowsPerPage={t('common.rows')}
          sx={{ borderTop: `1px solid ${c.border}` }}
        />
      </Paper>

      <ProductFormDialog
        open={editing !== null}
        product={editing}
        categories={categories}
        onClose={() => setEditing(null)}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={t('common.delete')}
        text={t('common.deleteConfirm', { name: deleting?.name })}
        danger
        loading={deleteMutation.isPending}
        onConfirm={() => deleteMutation.mutate(deleting.id)}
        onClose={() => setDeleting(null)}
      />
    </Box>
  );
}
