import jsQR from 'jsqr';
import QRCode from 'qrcode';

/** Ảnh QR dạng SVG, in ra tem vẫn nét. */
export function toQrSvg(text: string): Promise<string> {
  return QRCode.toString(text, { type: 'svg', margin: 4, errorCorrectionLevel: 'M' });
}

/** Đọc mã QR trong một khung hình, hoặc null nếu không có. */
export function readQr(image: { data: Uint8ClampedArray; width: number; height: number }): string | null {
  return jsQR(image.data, image.width, image.height, { inversionAttempts: 'dontInvert' })?.data || null;
}
