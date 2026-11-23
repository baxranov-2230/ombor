import { useEffect, useState } from 'react';

/**
 * Qiymatni kechiktirib qaytaradi.
 *
 * Qidiruv maydonida kerak: har bir bosilgan harf uchun serverga so'rov
 * yuborish tarmoqni ham, bazani ham keraksiz yuklaydi.
 */
export default function useDebounce(value, delay = 300) {
  const [debounced, setDebounced] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);

  return debounced;
}
