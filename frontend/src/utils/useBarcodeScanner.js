import { useEffect, useRef } from 'react';

/**
 * Shtrix-kod skanerini "eshitadi".
 *
 * Skaner klaviatura sifatida ishlaydi: kodni juda tez teradi va Enter
 * bilan tugatadi. Odam esa sekinroq yozadi — farqni belgilar orasidagi
 * vaqt bo'yicha aniqlaymiz (`maxDelay`).
 *
 * Shu tufayli alohida "skanerlash maydoni" kerak emas: kassir kursorni
 * hech qayerga qo'ymasdan skanerlaydi, xuddi haqiqiy kassadagidek.
 */
export default function useBarcodeScanner(onScan, { minLength = 4, maxDelay = 50 } = {}) {
  const buffer = useRef('');
  const lastTime = useRef(0);

  useEffect(() => {
    function handleKey(event) {
      // Foydalanuvchi maydonga yozayotgan bo'lsa aralashmaymiz —
      // aks holda tovar nomini qidirayotgan kassirning matni
      // "skanerlangan kod" deb tushunilardi.
      const tag = event.target?.tagName;
      const typingInField =
        tag === 'INPUT' || tag === 'TEXTAREA' || event.target?.isContentEditable;

      const now = Date.now();
      const gap = now - lastTime.current;
      lastTime.current = now;

      // Uzoq tanaffus — yangi kod boshlandi.
      if (gap > maxDelay) buffer.current = '';

      if (event.key === 'Enter') {
        const code = buffer.current;
        buffer.current = '';
        if (code.length >= minLength) {
          // Skaner Enter'i formani yubormasligi kerak.
          event.preventDefault();
          onScan(code);
        }
        return;
      }

      // Faqat bitta belgili tugmalar (Shift, Ctrl va h.k. emas).
      if (event.key.length === 1) {
        // Maydonga yozilayotgan bo'lsa, buferni to'ldiramiz-u, lekin
        // tez terish (skaner) bo'lgandagina ishga tushamiz.
        if (typingInField && gap > maxDelay) return;
        buffer.current += event.key;
      }
    }

    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [onScan, minLength, maxDelay]);
}
