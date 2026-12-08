/**
 * Kassadagi ovozli qidiruv: «uchta qizil chiqilloq ruchka» → savatga 3 dona.
 *
 * Oqim: mikrofon (bosish yoki F2 ni bosib turish) → brauzer nutqni
 * matnga aylantiradi (bir nechta variant) → server aqlli qidiruv qiladi
 * va miqdorni ajratadi → natijaga qarab:
 *   single   — tovar savatga darhol qo'shiladi, signal va «Qo'shildi»;
 *   multiple — tanlash oynasi (1–9 tugmalari);
 *   none     — «topilmadi».
 *
 * Qidiruv atayin SERVERDA, mahalliy katalogda emas (oddiy qidiruvdan
 * farqli): imlo xatosiga chidamlilik va kirill/lotin moslashuvi
 * pg_trgm'ga tayanadi, va ovoz baribir internetsiz ishlamaydi.
 */
import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { Box, ButtonBase, Tooltip, useTheme } from '@mui/material';
import { MicNoneRounded, MicRounded } from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import { errorMessage, productApi } from '../../api';
import useCartStore from '../../store/cartStore';
import useVoiceStore, { VOICE_LANGS } from '../../store/voiceStore';
import { playError, playStart, playSuccess } from '../../utils/feedbackSound';
import { qty as fmtQty } from '../../utils/format';
import useSpeechRecognition, { speechSupported } from '../../utils/useSpeechRecognition';
import VoicePickDialog from './VoicePickDialog';
import { MicButton, VoiceStatusPopper, fitQty } from './voiceUi';

// Bosib turib gapirish tugmasi. F2 brauzerda hech narsaga band emas va
// kassa klaviaturasida qo'l ostida.
const HOTKEY = 'F2';
// F2 qo'yib yuborilgach tinglash shuncha vaqt davom etadi. Kassir tugmani
// odatda oxirgi so'z bilan BIR VAQTDA qo'yadi — darhol to'xtatilsa so'z
// oxiri kesilib qolardi («lampochka» → «lamq»).
const RELEASE_GRACE_MS = 600;

/**
 * `ref.submitText(text)` — qidiruv satriga YOZILGAN matn uchun xuddi shu oqim
 * («3 ruchka» + Enter → savatga 3 dona). Ovozli va yozma kiritish bitta
 * mantiqdan o'tadi: miqdor, imlo xatosi, tanlash oynasi bir xil.
 * `onTextAdded` — yozma matndan tovar qo'shilganda (satrni tozalash uchun).
 */
const VoiceSearch = forwardRef(function VoiceSearch({ onTextAdded }, ref) {
  const { t } = useTranslation();
  const theme = useTheme();
  const c = theme.palette.custom;
  const addToCart = useCartStore((s) => s.add);

  const anchorRef = useRef(null);
  const resetTimer = useRef(null);

  const lang = useVoiceStore((s) => s.lang);
  const switchLang = useVoiceStore((s) => s.toggleLang);
  // Tinglash holati hook'da; bu yerda — undan keyingilari.
  const [phase, setPhase] = useState('idle'); // idle | processing | success | error
  const [message, setMessage] = useState('');
  const [pick, setPick] = useState(null); // { transcript, items, quantity }
  // Joriy so'rov qayerdan: ovoz yoki qidiruv satri.
  const source = useRef('voice');

  const flash = useCallback((nextPhase, text, ms) => {
    clearTimeout(resetTimer.current);
    setPhase(nextPhase);
    setMessage(text);
    resetTimer.current = setTimeout(() => setPhase('idle'), ms);
  }, []);

  useEffect(() => () => clearTimeout(resetTimer.current), []);

  const addProduct = useCallback(
    (product, quantity) => {
      const n = fitQty(quantity, product);
      addToCart(product, n);
      playSuccess();
      flash('success', t('sale.voice.added', { name: product.name, qty: fmtQty(n) }), 1800);
      if (source.current === 'text') onTextAdded?.();
    },
    [addToCart, flash, t, onTextAdded],
  );

  const handleResult = useCallback(
    async (alternatives) => {
      clearTimeout(resetTimer.current);
      setPhase('processing');
      setMessage(alternatives[0]);
      try {
        const res = await productApi.smartSearch({ transcripts: alternatives });
        if (res.match === 'single') {
          addProduct(res.items[0], res.quantity);
        } else if (res.match === 'multiple') {
          setPhase('idle');
          setPick({ transcript: res.transcript, items: res.items, quantity: res.quantity });
        } else {
          playError();
          flash('error', t('sale.voice.notFound', { text: res.transcript }), 3000);
        }
      } catch (err) {
        playError();
        flash('error', errorMessage(err), 3000);
      }
    },
    [addProduct, flash, t],
  );

  const handleError = useCallback(
    (code) => {
      playError();
      flash('error', t(`sale.voice.errors.${code}`), 4000);
    },
    [flash, t],
  );

  const speech = useSpeechRecognition({ onResult: handleResult, onError: handleError });
  const status = speech.listening ? 'listening' : phase;

  const busy = speech.listening || phase === 'processing' || Boolean(pick);

  const begin = () => {
    if (busy) return;
    source.current = 'voice';
    clearTimeout(resetTimer.current);
    setPhase('idle');
    playStart();
    speech.start(VOICE_LANGS[lang]);
  };

  useImperativeHandle(
    ref,
    () => ({
      /** false — hozir band (tinglayapti / qidiryapti / tanlash ochiq). */
      submitText(text) {
        if (busy || !text.trim()) return false;
        source.current = 'text';
        handleResult([text.trim()]);
        return true;
      },
    }),
    [busy, handleResult],
  );

  // F2: bosilganda tinglash boshlanadi, qo'yib yuborilganda tugaydi.
  // Ref orqali: tinglovchi bir marta o'rnatiladi, lekin har doim eng
  // so'nggi holatni ko'radi.
  const beginRef = useRef(begin);
  beginRef.current = begin;
  const { stop } = speech;
  useEffect(() => {
    let releaseTimer = null;
    function down(event) {
      if (event.key !== HOTKEY || event.repeat) return;
      event.preventDefault();
      clearTimeout(releaseTimer);
      beginRef.current();
    }
    function up(event) {
      if (event.key !== HOTKEY) return;
      event.preventDefault();
      clearTimeout(releaseTimer);
      releaseTimer = setTimeout(stop, RELEASE_GRACE_MS);
    }
    window.addEventListener('keydown', down);
    window.addEventListener('keyup', up);
    return () => {
      clearTimeout(releaseTimer);
      window.removeEventListener('keydown', down);
      window.removeEventListener('keyup', up);
    };
  }, [stop]);

  return (
    <>
      <Box ref={anchorRef} sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
        <Tooltip title={t('sale.voice.lang')}>
          <ButtonBase
            onClick={switchLang}
            disabled={speech.listening}
            sx={{
              px: 0.75,
              height: 24,
              borderRadius: '6px',
              fontSize: '0.7rem',
              fontWeight: 700,
              letterSpacing: 0.5,
              color: c.textMuted,
              border: `1px solid ${c.border}`,
              '&:hover': { color: c.text, borderColor: c.textMuted },
            }}
          >
            {lang.toUpperCase()}
          </ButtonBase>
        </Tooltip>

        <MicButton
          status={status}
          label={t('sale.voice.start')}
          tooltip={
            speechSupported
              ? `${t('sale.voice.start')} · ${t('sale.voice.hint')}`
              : t('sale.voice.errors.notSupported')
          }
          idleIcon={<MicNoneRounded fontSize="small" />}
          activeIcon={<MicRounded fontSize="small" />}
          pressed={speech.listening}
          onClick={() => (speech.listening ? speech.stop() : begin())}
        />
      </Box>

      <VoiceStatusPopper
        anchorEl={anchorRef.current}
        status={status}
        title={
          {
            listening: t('sale.voice.listening'),
            processing: t('sale.voice.processing'),
            success: message,
            error: message,
          }[status]
        }
        detail={
          status === 'listening'
            ? speech.interim
              ? `«${speech.interim}»`
              : t('sale.voice.example')
            : status === 'processing' && message
              ? `«${message}»`
              : null
        }
        detailNoWrap={status === 'processing'}
      />

      <VoicePickDialog
        open={Boolean(pick)}
        transcript={pick?.transcript}
        items={pick?.items || []}
        quantity={pick?.quantity}
        onClose={() => setPick(null)}
        onPick={(product, quantity) => {
          setPick(null);
          addProduct(product, quantity);
        }}
      />
    </>
  );
});

export default VoiceSearch;
