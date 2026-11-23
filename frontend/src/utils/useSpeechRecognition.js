import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Brauzerning nutqni tanish API'si (Web Speech API) uchun o'ram.
 *
 * Chrome va Edge'da ishlaydi (`webkitSpeechRecognition`), Firefox'da
 * yo'q. Nutq Google serverlarida taniladi, shuning uchun internet kerak.
 * Mikrofon faqat xavfsiz sahifada ochiladi: HTTPS yoki localhost.
 *
 * Bir martalik rejim (`continuous = false`): kassir bitta ibora aytadi,
 * pauzadan keyin tanish o'zi tugaydi. Tugmani bosib turib gapirish
 * rejimida `stop()` qo'yib yuborilganda chaqiriladi — shu paytgacha
 * eshitilgani baribir natija sifatida keladi.
 *
 * Natija — bitta matn emas, VARIANTLAR ro'yxati (`maxAlternatives`):
 * birinchi variant har doim ham to'g'risi emas, server ularning
 * eng mosini tanlaydi.
 *
 * Uzluksiz rejim (`continuous: true`) — ro'yxatni aytish uchun: tovarlar
 * orasidagi pauza yozuvni to'xtatmaydi. Brauzer har bir pauzani alohida
 * yakuniy bo'lak qiladi; ular vergul bilan birlashtiriladi — server uni
 * «yumshoq» chegara deb oladi (pauza tovar nomining o'rtasida ham bo'lishi
 * mumkin). Yozuv tugmani qayta bosganda yoki `silenceMs` davomida yangi
 * so'z kelmasa tugaydi.
 */

const Recognition =
  typeof window !== 'undefined'
    ? window.SpeechRecognition || window.webkitSpeechRecognition
    : undefined;

export const speechSupported = Boolean(Recognition);

/** Brauzer xato kodi → tarjima kaliti (`sale.voice.errors.*`). */
const ERROR_KEYS = {
  'not-allowed': 'notAllowed',
  'service-not-allowed': 'notAllowed',
  'no-speech': 'noSpeech',
  'audio-capture': 'audioCapture',
  network: 'network',
  'language-not-supported': 'language',
};

export default function useSpeechRecognition({
  onResult,
  onError,
  maxAlternatives = 3,
  continuous = false,
  silenceMs = null,
}) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState('');

  const recognitionRef = useRef(null);
  // Qayta chaqiruvlar ref'da: aks holda `start` ichida yaratilgan
  // obyekt eski (yopilib qolgan) funksiyalarni chaqirib qolardi.
  const handlers = useRef({ onResult, onError });
  handlers.current = { onResult, onError };

  const start = useCallback(
    (lang) => {
      if (!Recognition) {
        handlers.current.onError?.('notSupported');
        return;
      }
      if (!window.isSecureContext) {
        handlers.current.onError?.('insecure');
        return;
      }
      if (recognitionRef.current) return; // allaqachon tinglayapti

      const recognition = new Recognition();
      recognition.lang = lang;
      recognition.continuous = continuous;
      recognition.interimResults = true;
      recognition.maxAlternatives = maxAlternatives;

      // Yakunlangan matn variantlari va hali yakunlanmagan (oraliq) qismi.
      // Oraliq qism ham NATIJA: brauzer oxirgi bo'lakni yakunlab ulgurmay
      // to'xtashi mumkin (tugma qo'yib yuborildi, sukunat taymeri, tarmoq),
      // va kassir panelda ko'rgan so'zlar yo'qolib ketmasligi kerak.
      let finals = [];
      let tail = '';
      let errorCode = null;
      let cancelled = false;

      // Sukunat taymeri: oxirgi so'zdan `silenceMs` o'tsa — yozuv tugaydi.
      // Boshida ikki barobar uzunroq: kassirga gapni boshlashga vaqt kerak.
      let silenceTimer = null;
      const armSilence = (ms) => {
        if (!silenceMs) return;
        clearTimeout(silenceTimer);
        silenceTimer = setTimeout(() => recognition.stop(), ms);
      };

      // Butun ibora variantlari. Uzluksiz rejimda bo'laklar (pauzalar)
      // vergul bilan qo'shiladi; k-variant — har bo'lakning k-varianti.
      const collect = () => {
        const count = Math.min(Math.max(0, ...finals.map((r) => r.length)), maxAlternatives);
        let variants = Array.from({ length: count }, (_, k) =>
          finals.map((r) => (r[k] || r[0]).transcript.trim()).filter(Boolean).join(', '),
        ).filter(Boolean);
        const rest = tail.trim();
        if (rest) variants = variants.length ? variants.map((v) => `${v}, ${rest}`) : [rest];
        return [...new Set(variants)];
      };

      recognition.onresult = (event) => {
        armSilence(silenceMs);
        // Har safar boshidan yig'iladi: brauzer oldingi bo'lakni keyinroq
        // tuzatishi mumkin. Bir martalik rejimda bo'lak bitta bo'ladi.
        finals = [];
        tail = '';
        for (let i = 0; i < event.results.length; i += 1) {
          const result = event.results[i];
          if (result.isFinal) finals.push(result);
          else tail += result[0].transcript;
        }
        setInterim(collect()[0] || '');
      };

      recognition.onerror = (event) => {
        if (event.error === 'aborted') cancelled = true;
        else errorCode = ERROR_KEYS[event.error] || 'generic';
      };

      recognition.onend = () => {
        clearTimeout(silenceTimer);
        recognitionRef.current = null;
        setListening(false);
        setInterim('');
        // `aborted` — o'zimiz to'xtatdik (sahifadan chiqildi va h.k.).
        if (cancelled) return;
        const variants = collect();
        // Ruxsat yo'q — matn bo'lishi mumkin emas. Boshqa xatolarda
        // (tarmoq uzildi, jimlik) shu paytgacha eshitilgani ishlatiladi.
        if (variants.length && errorCode !== 'notAllowed') {
          handlers.current.onResult?.(variants);
        } else {
          handlers.current.onError?.(errorCode || 'noSpeech');
        }
      };

      recognitionRef.current = recognition;
      setInterim('');
      setListening(true);
      try {
        recognition.start();
        armSilence(silenceMs && silenceMs * 2);
      } catch {
        // Ikki marta tez bosilganda brauzer `InvalidStateError` beradi.
        recognitionRef.current = null;
        setListening(false);
      }
    },
    [maxAlternatives, continuous, silenceMs],
  );

  const stop = useCallback(() => {
    recognitionRef.current?.stop();
  }, []);

  // Sahifadan chiqilganda mikrofon yonib qolmasin.
  useEffect(() => () => recognitionRef.current?.abort(), []);

  return { listening, interim, start, stop };
}
