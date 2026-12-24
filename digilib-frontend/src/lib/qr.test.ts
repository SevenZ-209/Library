import QRCode from 'qrcode';
import { expect, it } from 'vitest';
import { readQr, toQrSvg } from './qr';

/** Vẽ mã QR ra điểm ảnh như camera chụp được. */
function draw(text: string, scale = 6, margin = 4) {
  const { modules } = QRCode.create(text, { errorCorrectionLevel: 'M' });
  const side = (modules.size + margin * 2) * scale;
  const data = new Uint8ClampedArray(side * side * 4).fill(255);
  for (let y = 0; y < side; y++) {
    for (let x = 0; x < side; x++) {
      const row = Math.floor(y / scale) - margin;
      const col = Math.floor(x / scale) - margin;
      const isInside = row >= 0 && col >= 0 && row < modules.size && col < modules.size;
      if (isInside && modules.get(row, col)) data.fill(0, (y * side + x) * 4, (y * side + x) * 4 + 3);
    }
  }
  return { data, width: side, height: side };
}

it('đọc lại đúng mã đã in trên tem', () => {
  expect(readQr(draw('DL000123'))).toBe('DL000123');
});

it('khung hình không có mã thì trả về null', () => {
  expect(readQr({ data: new Uint8ClampedArray(100 * 100 * 4).fill(255), width: 100, height: 100 })).toBeNull();
});

it('tem là ảnh SVG', async () => {
  expect(await toQrSvg('DL000123')).toContain('<svg');
});
