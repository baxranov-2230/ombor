/**
 * Kassa — dasturning asosiy ekrani.
 *
 * Ikki ustun: chapda tovar gridi, o'ngda savat. Kassir kun bo'yi aynan
 * shu ekranda ishlaydi, shuning uchun bu yerda hech qanday ortiqcha
 * element yo'q va eng ko'p bosiladigan tugma («To'lash») eng katta.
 *
 * Tovarlar ro'yxati bir marta to'liq yuklanadi va MAHALLIY qidiriladi:
 * har bir harf uchun serverga borish sekin, va tarmoq uzilganda savdo
 * to'xtab qolardi. Istisno — ovozli qidiruv (`VoiceSearch`): u serverda,
 * chunki imlo xatosiga chidamli qidiruv pg_trgm'ga tayanadi.
 */
import { useCallback, useMemo, useRef, useState } from 'react';
import {
  Badge,
  Box,
  Button,
  Chip,
  IconButton,
  InputAdornment,
  Paper,
  TextField,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import {
  ClearRounded,
  PauseCircleOutlineRounded,
  SearchRounded,
  ShoppingCartOutlined,
  StarRounded,
} from '@mui/icons-material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import { categoryApi, errorMessage, productApi, saleApi } from '../api';
import CartPanel from '../components/sale/CartPanel';
import HeldCartsDialog from '../components/sale/HeldCartsDialog';
import PaymentDialog from '../components/sale/PaymentDialog';
import ProductGrid from '../components/sale/ProductGrid';
import ScrollRow from '../components/common/ScrollRow';
import ReceiptDialog from '../components/sale/ReceiptDialog';
import VoiceSearch from '../components/sale/VoiceSearch';
import useAuthStore from '../store/authStore';
import useCartStore from '../store/cartStore';
import useBarcodeScanner from '../utils/useBarcodeScanner';
import { colorForName } from '../theme';

export default function SalePage() {
  const { t } = useTranslation();
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('lg'));
  const queryClient = useQueryClient();
  const c = theme.palette.custom;

  const store = useAuthStore((s) => s.store);
  const cart = useCartStore();

  const [search, setSearch] = useState('');
  const [categoryId, setCategoryId] = useState('all');
  const [payOpen, setPayOpen] = useState(false);
  const [payType, setPayType] = useState('cash');
  const [heldOpen, setHeldOpen] = useState(false);
  const [receipt, setReceipt] = useState(null);
  const [cartOpen, setCartOpen] = useState(false); // telefonda savat
  const voiceRef = useRef(null);

  const { data: products = [], isLoading } = useQuery({
    queryKey: ['pos-catalog'],
    queryFn: productApi.posCatalog,
    // Katalog kamdan-kam o'zgaradi, kassa esa uni doim ko'rsatib
    // turadi — besh daqiqa mos oraliq.
    staleTime: 5 * 60_000,
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => categoryApi.list(),
    staleTime: 10 * 60_000,
  });

  const { data: held = [] } = useQuery({
    queryKey: ['held-carts'],
    queryFn: saleApi.heldList,
  });

  // --- Qidiruv va filtr (mahalliy) ---
  const filtered = useMemo(() => {
    let list = products;

    if (categoryId === 'fav') {
      list = list.filter((p) => p.is_favorite);
    } else if (categoryId !== 'all') {
      list = list.filter((p) => p.category_id === categoryId);
    }

    const term = search.trim().toLowerCase();
    if (term) {
      // Tasnif bo'yicha ham: kassir tovarni nomi bilan emas, xalqona
      // atamasi bilan («chiqilloq ruchka») qidirishi mumkin.
      list = list.filter(
        (p) =>
          p.name.toLowerCase().includes(term) ||
          (p.barcode || '').includes(term) ||
          (p.search_keywords || '').toLowerCase().includes(term),
      );
    }

    return list;
  }, [products, categoryId, search]);

  // --- Shtrix-kod skaneri ---
  const handleScan = useCallback(
    (code) => {
      const found = products.find((p) => p.barcode === code);
      if (found) {
        cart.add(found, 1);
        // Qisqa signal: kassir ekranga qaramasdan ham skanerlash
        // o'tganini bilishi kerak.
        toast.success(`${found.name} +1`, { autoClose: 1200, hideProgressBar: true });
      } else {
        toast.error(t('sale.notFound', { code }));
      }
    },
    [products, cart, t],
  );

  useBarcodeScanner(handleScan);

  // --- Chekni yopish ---
  const sellMutation = useMutation({
    mutationFn: (payload) => saleApi.create(payload),
    onSuccess: (sale) => {
      setPayOpen(false);
      setReceipt(sale);
      cart.clear();
      // Qoldiqlar o'zgardi — katalogni yangilaymiz.
      queryClient.invalidateQueries({ queryKey: ['pos-catalog'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const holdMutation = useMutation({
    mutationFn: (payload) => saleApi.hold(payload),
    onSuccess: () => {
      cart.clear();
      queryClient.invalidateQueries({ queryKey: ['held-carts'] });
      toast.success(t('sale.hold'));
    },
    onError: (err) => toast.error(errorMessage(err)),
  });

  const openPayment = (type) => {
    if (cart.items.length === 0) {
      toast.info(t('sale.emptyCart'));
      return;
    }
    setPayType(type);
    setPayOpen(true);
  };

  const totals = cart.totals();

  // --- Kategoriya chiplari ---
  // Bosilgan chip qisman yashiringan bo'lsa — to'liq ko'rinadigan qilib siljitamiz.
  const pickCategory = (id) => (event) => {
    setCategoryId(id);
    event.currentTarget.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'nearest' });
  };

  // Sig'maganlari o'ngga siljiydi; `ScrollRow` davomi borligini strelka
  // va xira chet bilan ko'rsatadi.
  const chips = (
    <ScrollRow
      sx={{
        // Ustun balandligi cheklangan flex: shrink bo'lsa chiplar
        // tepadan-pastdan qisilib, kesilib qolardi.
        flexShrink: 0,
        mb: 0.5,
      }}
    >
      <Chip
        label={t('sale.all')}
        onClick={pickCategory('all')}
        sx={chipSx(categoryId === 'all', c.accent, c)}
      />
      <Chip
        icon={<StarRounded sx={{ fontSize: 16 }} />}
        label={t('sale.favorites')}
        onClick={pickCategory('fav')}
        sx={chipSx(categoryId === 'fav', c.warn, c)}
      />
      {categories.map((cat) => (
        <Chip
          key={cat.id}
          label={cat.name}
          onClick={pickCategory(cat.id)}
          sx={chipSx(categoryId === cat.id, cat.color || colorForName(cat.name), c)}
        />
      ))}
    </ScrollRow>
  );

  return (
    <Box
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1fr) 400px' },
        gap: 2,
        // Ekran balandligiga moslashadi: grid va savat alohida
        // siljiydi, sahifaning o'zi esa qimirlamaydi. Kassada
        // butun sahifani siljitish savatni ko'zdan yo'qotardi.
        height: { lg: 'calc(100dvh - 64px - 40px)' },
      }}
    >
      {/* --- Chap ustun: tovarlar --- */}
      <Box sx={{ display: 'flex', flexDirection: 'column', minWidth: 0, minHeight: 0 }}>
        <TextField
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          // Enter — yozilgan matnni savatga: «3 ruchka» → 3 dona (ovozli
          // qidiruv bilan bir xil mantiq: miqdor, imlo xatosi, tanlash).
          // Faqat raqam — shtrix-kod: uni skaner tinglovchisi hal qiladi,
          // aks holda skanerlangan tovar ikki marta tushardi.
          onKeyDown={(e) => {
            if (e.key !== 'Enter' || e.nativeEvent.isComposing) return;
            const term = search.trim();
            if (!term || /^\d+$/.test(term)) return;
            e.preventDefault();
            voiceRef.current?.submitText(term);
          }}
          placeholder={t('sale.searchEnter')}
          fullWidth
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <SearchRounded sx={{ color: c.textMuted }} />
              </InputAdornment>
            ),
            endAdornment: (
              <InputAdornment position="end" sx={{ gap: 0.5 }}>
                {search && (
                  <IconButton size="small" onClick={() => setSearch('')}>
                    <ClearRounded fontSize="small" />
                  </IconButton>
                )}
                <VoiceSearch ref={voiceRef} onTextAdded={() => setSearch('')} />
              </InputAdornment>
            ),
          }}
          sx={{ mb: 1.5, flexShrink: 0 }}
        />

        {chips}

        <Box sx={{ flexGrow: 1, overflowY: 'auto', mt: 0.5, minHeight: 0 }}>
          <ProductGrid
            products={filtered}
            loading={isLoading}
            currency={store?.currency}
            lowThreshold={Number(store?.low_stock_threshold) || 0}
            onPick={(product) => cart.add(product, 1)}
          />
        </Box>
      </Box>

      {/* --- O'ng ustun: savat --- */}
      {!isMobile && (
        <CartPanel
          currency={store?.currency}
          heldCount={held.length}
          onOpenHeld={() => setHeldOpen(true)}
          onHold={() =>
            holdMutation.mutate({
              items: cart.items,
              total: totals.total,
              customer_id: cart.customerId,
            })
          }
          onPay={() => openPayment('cash')}
          onDebt={() => openPayment('debt')}
        />
      )}

      {/* Telefonda savat pastdagi tugma orqali ochiladi */}
      {isMobile && (
        <>
          <Paper
            sx={{
              position: 'fixed',
              left: 12,
              right: 12,
              bottom: 74,
              p: 1,
              borderRadius: '16px',
              display: 'flex',
              alignItems: 'center',
              gap: 1,
              bgcolor: c.surfaceAlt,
              zIndex: 10,
            }}
          >
            <Badge badgeContent={totals.count} color="primary">
              <ShoppingCartOutlined sx={{ color: c.textMuted }} />
            </Badge>
            <Typography className="num" sx={{ fontWeight: 700, flexGrow: 1, ml: 1 }}>
              {totals.total.toLocaleString('ru-RU')}
            </Typography>
            <Tooltip title={t('sale.held')}>
              <IconButton onClick={() => setHeldOpen(true)}>
                <Badge badgeContent={held.length} color="warning">
                  <PauseCircleOutlineRounded />
                </Badge>
              </IconButton>
            </Tooltip>
            <Button variant="contained" onClick={() => setCartOpen(true)} disabled={totals.count === 0}>
              {t('sale.cart')}
            </Button>
          </Paper>

          <CartPanel
            mobile
            open={cartOpen}
            onClose={() => setCartOpen(false)}
            currency={store?.currency}
            heldCount={held.length}
            onOpenHeld={() => setHeldOpen(true)}
            onHold={() =>
              holdMutation.mutate({
                items: cart.items,
                total: totals.total,
                customer_id: cart.customerId,
              })
            }
            onPay={() => openPayment('cash')}
            onDebt={() => openPayment('debt')}
          />
        </>
      )}

      <PaymentDialog
        open={payOpen}
        initialType={payType}
        currency={store?.currency}
        busy={sellMutation.isPending}
        onClose={() => setPayOpen(false)}
        onSubmit={(payload) => sellMutation.mutate(payload)}
      />

      <HeldCartsDialog
        open={heldOpen}
        carts={held}
        currency={store?.currency}
        onClose={() => setHeldOpen(false)}
        onResume={(entry) => {
          cart.load(entry.items, entry.customer_id);
          saleApi.dropHeld(entry.id).finally(() => {
            queryClient.invalidateQueries({ queryKey: ['held-carts'] });
          });
          setHeldOpen(false);
        }}
        onDrop={(id) =>
          saleApi.dropHeld(id).then(() => {
            queryClient.invalidateQueries({ queryKey: ['held-carts'] });
          })
        }
      />

      <ReceiptDialog
        sale={receipt}
        store={store}
        open={Boolean(receipt)}
        onClose={() => setReceipt(null)}
      />
    </Box>
  );
}

/** Faol chip urg'u rangida, qolganlari fonga chekinadi. */
function chipSx(active, tone, c) {
  return {
    flexShrink: 0,
    cursor: 'pointer',
    bgcolor: active ? `${tone}26` : c.surface,
    color: active ? tone : c.textMuted,
    border: `1px solid ${active ? `${tone}66` : c.border}`,
    '& .MuiChip-icon': { color: active ? tone : c.textMuted },
    '&:hover': { bgcolor: active ? `${tone}33` : c.surfaceAlt },
  };
}
