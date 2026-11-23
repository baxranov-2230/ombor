/**
 * Chek: ekranda ko'rsatish va chop etish.
 *
 * Chop etish uchun alohida CSS ishlatiladi — 58/80 mm chek printeri
 * uchun. Brauzerning oddiy chop etishi A4 ni nazarda tutadi va chekni
 * varaqning burchagiga chizib qo'yardi.
 */
import { useRef } from 'react';
import {
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  Divider,
  Typography,
  useTheme,
} from '@mui/material';
import { PrintOutlined } from '@mui/icons-material';
import { useTranslation } from 'react-i18next';

import { formatDateTime, money, qty as fmtQty } from '../../utils/format';

export default function ReceiptDialog({ sale, store, open, onClose }) {
  const { t } = useTranslation();
  const theme = useTheme();
  const printRef = useRef(null);
  const c = theme.palette.custom;

  if (!sale) return null;

  const handlePrint = () => {
    // Yangi oyna: asosiy sahifaning stillari chekka aralashmasligi
    // va chop etishdan keyin ilova holati o'zgarmasligi uchun.
    const win = window.open('', '_blank', 'width=380,height=640');
    if (!win) return;

    win.document.write(`
      <!doctype html><html><head><meta charset="utf-8"><title>${t('sale.receiptNo', { no: sale.receipt_no })}</title>
      <style>
        @page { size: 80mm auto; margin: 3mm; }
        body { font-family: "Courier New", monospace; font-size: 12px; color: #000; margin: 0; }
        .center { text-align: center; }
        .row { display: flex; justify-content: space-between; gap: 8px; }
        .muted { color: #444; font-size: 11px; }
        hr { border: none; border-top: 1px dashed #000; margin: 6px 0; }
        .total { font-size: 15px; font-weight: bold; }
        table { width: 100%; border-collapse: collapse; }
        td { padding: 1px 0; vertical-align: top; }
        .r { text-align: right; white-space: nowrap; }
      </style></head><body>${printRef.current.innerHTML}</body></html>
    `);
    win.document.close();
    win.focus();
    win.print();
    win.close();
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
      <DialogContent sx={{ p: 3 }}>
        <Box
          ref={printRef}
          sx={{
            fontFamily: '"Courier New", monospace',
            fontSize: 13,
            color: 'text.primary',
            '& .row': { display: 'flex', justifyContent: 'space-between', gap: 1 },
            '& .center': { textAlign: 'center' },
            '& .r': { textAlign: 'right', whiteSpace: 'nowrap' },
            '& table': { width: '100%', borderCollapse: 'collapse' },
            '& td': { padding: '1px 0', verticalAlign: 'top' },
          }}
        >
          <div className="center">
            <strong style={{ fontSize: 15 }}>{store?.name}</strong>
            {store?.receipt_header && <div className="muted">{store.receipt_header}</div>}
            {store?.phone && <div className="muted">{store.phone}</div>}
          </div>

          <hr />

          <div className="row">
            <span>{t('sale.receiptNo', { no: sale.receipt_no })}</span>
            <span>{formatDateTime(sale.created_at)}</span>
          </div>
          {sale.seller_name && (
            <div className="row muted">
              <span>{t('sale.soldBy')}</span>
              <span>{sale.seller_name}</span>
            </div>
          )}
          {sale.customer_name && (
            <div className="row muted">
              <span>{t('sale.customer')}</span>
              <span>{sale.customer_name}</span>
            </div>
          )}

          <hr />

          <table>
            <tbody>
              {sale.items.map((item) => (
                <tr key={item.id}>
                  <td>
                    {item.product_name}
                    <br />
                    <span className="muted">
                      {fmtQty(item.qty)} {item.unit} × {money(item.price)}
                      {item.discount > 0 && ` − ${money(item.discount)}`}
                    </span>
                  </td>
                  <td className="r">{money(item.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <hr />

          <div className="row">
            <span>{t('sale.subtotal')}</span>
            <span>{money(sale.subtotal)}</span>
          </div>
          {Number(sale.discount_total) > 0 && (
            <div className="row">
              <span>{t('sale.discount')}</span>
              <span>− {money(sale.discount_total)}</span>
            </div>
          )}
          <div className="row total">
            <span>{t('sale.total')}</span>
            <span>{money(sale.total)}</span>
          </div>

          {Number(sale.cash_received) > 0 && (
            <>
              <div className="row muted">
                <span>{t('sale.received')}</span>
                <span>{money(sale.cash_received)}</span>
              </div>
              <div className="row muted">
                <span>{t('sale.change')}</span>
                <span>{money(sale.change_given)}</span>
              </div>
            </>
          )}
          {Number(sale.debt_remaining) > 0 && (
            <div className="row">
              <span>{t('sale.debt')}</span>
              <span>{money(sale.debt_remaining)}</span>
            </div>
          )}

          <hr />
          <div className="center muted">
            {store?.receipt_footer || 'Xaridingiz uchun rahmat!'}
          </div>
        </Box>
      </DialogContent>

      <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
        <Button onClick={onClose} color="inherit">
          {t('sale.newSale')}
        </Button>
        <Button variant="contained" startIcon={<PrintOutlined />} onClick={handlePrint}>
          {t('sale.print')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
