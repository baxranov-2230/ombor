/**
 * Ro'yxatni ovoz bilan aytish: «ikkita qizil ruchka, uchta katak daftar va
 * bitta oq o'chirg'ich» → savatga uch xil tovar birdaniga.
 *
 * Bittalik qidiruvdan (`VoiceSearch`) farqi:
 *   * tinglash UZLUKSIZ — tovarlar orasidagi pauza yozuvni to'xtatmaydi;
 *     tugmani qayta bosish yoki ~3.5 soniya jimlik yozuvni tugatadi
 *     (F4 ni bosib turish ham mumkin);
 *   * butun matn serverga bir marta yuboriladi, server uni tovarlarga
 *     bo'ladi va har biri uchun holat qaytaradi;
 *   * aniq topilganlari (`exact_match`) DARHOL savatga tushadi; tanlash
 *     kerak bo'lgan yoki topilmaganlari uchun aniqlashtirish oynasi ochiladi.
 *
 * Til tanlovi bittalik qidiruv bilan umumiy (`voiceStore`).
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Box } from '@mui/material';
import { RecordVoiceOverOutlined, RecordVoiceOverRounded } from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import { errorMessage, productApi } from '../../api';
import useCartStore from '../../store/cartStore';
import useVoiceStore, { VOICE_LANGS } from '../../store/voiceStore';
import { playError, playStart, playSuccess } from '../../utils/feedbackSound';
import useSpeechRecognition, { speechSupported } from '../../utils/useSpeechRecognition';
import VoiceBatchDialog from './VoiceBatchDialog';
import { MicButton, VoiceStatusPopper, fitQty } from './voiceUi';

// F4: F2 (bittalik qidiruv) yonida; F3 ataylab emas — u brauzerda «sahifadan
// qidirish»ni ochadi.
const HOTKEY = 'F4';
// Shuncha jimlikdan keyin ro'yxat tugadi deb hisoblanadi (boshida — ikki
// barobar). Qisqaroq bo'lsa, kassir javondagi keyingi tovarga qarab
// turganda yozuv uzilib qolardi; tezroq tugatish uchun — tugmani qayta bosish.
const SILENCE_MS = 3500;

export default function VoiceBatch() {
  const { t } = useTranslation();
  const addToCart = useCartStore((s) => s.add);
  const lang = useVoiceStore((s) => s.lang);

  const anchorRef = useRef(null);
  const resetTimer = useRef(null);

  const [phase, setPhase] = useState('idle'); // idle | processing | success | error
  const [message, setMessage] = useState('');
  const [review, setReview] = useState(null); // { transcript, results }

  const flash = useCallback((nextPhase, text, ms) => {
    clearTimeout(resetTimer.current);
    setPhase(nextPhase);
    setMessage(text);
    resetTimer.current = setTimeout(() => setPhase('idle'), ms);
  }, []);

  useEffect(() => () => clearTimeout(resetTimer.current), []);

  const addProduct = useCallback(
    (product, quantity) => addToCart(product, fitQty(quantity, product)),
    [addToCart],
  );

  const handleResult = useCallback(
    async (alternatives) => {
      clearTimeout(resetTimer.current);
      setPhase('processing');
      setMessage(alternatives[0]);
      try {
        const res = await productApi.voiceBatchSearch({ transcripts: alternatives });
        if (!res.results.length) {
          playError();
          flash('error', t('sale.voice.batch.nothing'), 3000);
          return;
        }

        const exact = res.results.filter((r) => r.status === 'exact_match');
        exact.forEach((r) => addProduct(r.items[0], r.quantity));

        if (exact.length === res.results.length) {
          playSuccess();
          flash('success', t('sale.voice.batch.added', { count: exact.length }), 2200);
          return;
        }

        // Aniqlarini allaqachon qo'shdik — kassir buni eshitsin, qolganini
        // oynada tanlaydi.
        if (exact.length) playSuccess();
        else playError();
        setPhase('idle');
        setReview({ transcript: res.transcript, results: res.results });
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

  const speech = useSpeechRecognition({
    onResult: handleResult,
    onError: handleError,
    continuous: true,
    silenceMs: SILENCE_MS,
  });
  const status = speech.listening ? 'listening' : phase;

  const begin = () => {
    if (speech.listening || phase === 'processing' || review) return;
    clearTimeout(resetTimer.current);
    setPhase('idle');
    playStart();
    speech.start(VOICE_LANGS[lang]);
  };

  // F4: bosilganda yozuv boshlanadi, qo'yib yuborilganda tugaydi.
  const beginRef = useRef(begin);
  beginRef.current = begin;
  const { stop } = speech;
  useEffect(() => {
    function down(event) {
      if (event.key !== HOTKEY || event.repeat) return;
      event.preventDefault();
      beginRef.current();
    }
    function up(event) {
      if (event.key !== HOTKEY) return;
      event.preventDefault();
      stop();
    }
    window.addEventListener('keydown', down);
    window.addEventListener('keyup', up);
    return () => {
      window.removeEventListener('keydown', down);
      window.removeEventListener('keyup', up);
    };
  }, [stop]);

  return (
    <>
      <Box ref={anchorRef} sx={{ display: 'inline-flex' }}>
        <MicButton
          status={status}
          label={t('sale.voice.batch.start')}
          tooltip={
            speechSupported
              ? `${t('sale.voice.batch.start')} · ${t('sale.voice.batch.hint')}`
              : t('sale.voice.errors.notSupported')
          }
          idleIcon={<RecordVoiceOverOutlined fontSize="small" />}
          activeIcon={<RecordVoiceOverRounded fontSize="small" />}
          pressed={speech.listening}
          onClick={() => (speech.listening ? speech.stop() : begin())}
        />
      </Box>

      <VoiceStatusPopper
        anchorEl={anchorRef.current}
        status={status}
        title={
          {
            listening: t('sale.voice.batch.listening'),
            processing: t('sale.voice.processing'),
            success: message,
            error: message,
          }[status]
        }
        detail={
          status === 'listening'
            ? speech.interim
              ? `«${speech.interim}»`
              : t('sale.voice.batch.example')
            : status === 'processing' && message
              ? `«${message}»`
              : null
        }
        detailNoWrap={status === 'processing'}
        footer={status === 'listening' ? t('sale.voice.batch.stopHint') : null}
      />

      <VoiceBatchDialog
        open={Boolean(review)}
        transcript={review?.transcript}
        results={review?.results || []}
        onPick={addProduct}
        onClose={(addedCount) => {
          setReview(null);
          if (addedCount > 0) {
            flash('success', t('sale.voice.batch.added', { count: addedCount }), 2200);
          }
        }}
      />
    </>
  );
}
