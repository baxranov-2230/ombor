/**
 * Gorizontal siljiydigan qator (masalan, kassadagi kategoriya chiplari).
 *
 * Skrollbar yashirin — u vizual shovqin. Lekin shunda qator sig'magani
 * KO'RINMAY qolardi: kassir o'ngda yana kategoriyalar borligini
 * bilmasdi. Shuning uchun davomi bor tomonda:
 *   * chet xiralashadi (davomi borligi ishorasi);
 *   * strelka tugmasi chiqadi — bosilsa qator bir ekranga siljiydi.
 * Sichqoncha g'ildiragi ham qatorni gorizontal siljitadi.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Box, IconButton, useTheme } from '@mui/material';
import { ChevronLeftRounded, ChevronRightRounded } from '@mui/icons-material';

const FADE = 48; // xiralashgan chet kengligi, px

export default function ScrollRow({ children, gap = 1, sx }) {
  const theme = useTheme();
  const c = theme.palette.custom;
  const ref = useRef(null);
  const [edges, setEdges] = useState({ left: false, right: false });

  const update = useCallback(() => {
    const el = ref.current;
    if (!el) return;
    // 1px zaxira: kasrli o'lchamlarda oxirigacha siljigan qator ham
    // «yana bor» deb ko'rinib qolmasin.
    setEdges({
      left: el.scrollLeft > 1,
      right: el.scrollLeft + el.clientWidth < el.scrollWidth - 1,
    });
  }, []);

  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    update();
    // Oyna o'lchami ham, chiplar soni ham (kategoriyalar keyin yuklanadi)
    // o'zgarishi mumkin — ikkalasini kuzatamiz.
    const resize = new ResizeObserver(update);
    resize.observe(el);
    const mutation = new MutationObserver(update);
    mutation.observe(el, { childList: true });

    // G'ildirak: vertikal aylantirishni gorizontalga aylantiramiz.
    // `passive: false` — aks holda sahifa ham birga siljirdi.
    const onWheel = (event) => {
      if (Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
      if (el.scrollWidth <= el.clientWidth) return;
      event.preventDefault();
      el.scrollLeft += event.deltaY;
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => {
      resize.disconnect();
      mutation.disconnect();
      el.removeEventListener('wheel', onWheel);
    };
  }, [update]);

  const page = (direction) => {
    const el = ref.current;
    if (!el) return;
    el.scrollBy({ left: direction * el.clientWidth * 0.8, behavior: 'smooth' });
  };

  const arrow = (side) => {
    const isLeft = side === 'left';
    return (
      <Box
        sx={{
          position: 'absolute',
          top: 0,
          bottom: 0,
          [side]: 0,
          width: FADE,
          display: 'flex',
          alignItems: 'center',
          justifyContent: isLeft ? 'flex-start' : 'flex-end',
          // Fon rangidan shaffoflikka o'tish: chiplar ostidan «yo'qolib»
          // ketayotgandek ko'rinadi.
          background: `linear-gradient(to ${isLeft ? 'right' : 'left'}, ${c.bg} 45%, ${c.bg}00)`,
          pointerEvents: 'none',
          zIndex: 1,
        }}
      >
        <IconButton
          size="small"
          aria-label={isLeft ? 'Chapga' : "O'ngga"}
          onClick={() => page(isLeft ? -1 : 1)}
          sx={{
            pointerEvents: 'auto',
            width: 28,
            height: 28,
            bgcolor: c.surface,
            border: `1px solid ${c.border}`,
            color: c.text,
            boxShadow: '0 2px 8px rgba(0,0,0,0.12)',
            '&:hover': { bgcolor: c.surfaceAlt },
          }}
        >
          {isLeft ? <ChevronLeftRounded fontSize="small" /> : <ChevronRightRounded fontSize="small" />}
        </IconButton>
      </Box>
    );
  };

  return (
    <Box sx={{ position: 'relative', minWidth: 0, ...sx }}>
      <Box
        ref={ref}
        onScroll={update}
        sx={{
          display: 'flex',
          gap,
          py: 0.5,
          overflowX: 'auto',
          '&::-webkit-scrollbar': { display: 'none' },
          scrollbarWidth: 'none',
        }}
      >
        {children}
      </Box>
      {edges.left && arrow('left')}
      {edges.right && arrow('right')}
    </Box>
  );
}
