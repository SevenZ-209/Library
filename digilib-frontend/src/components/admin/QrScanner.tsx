import { useEffect, useRef, useState } from 'react';
import { readQr } from '@/lib/qr';

interface QrScannerProps {
  onScan: (text: string) => void;
}

/** Quét QR bằng camera. Trình duyệt chỉ cho dùng camera trên localhost hoặc HTTPS. */
export function QrScanner({ onScan }: QrScannerProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const onScanRef = useRef(onScan);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    onScanRef.current = onScan;
  }, [onScan]);

  useEffect(() => {
    let isStopped = false;
    let stream: MediaStream | null = null;
    let timer: number | undefined;
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d', { willReadFrequently: true });

    const scan = () => {
      const video = videoRef.current;
      if (isStopped || !video || !context) return;
      if (video.videoWidth > 0) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        context.drawImage(video, 0, 0);
        const text = readQr(context.getImageData(0, 0, canvas.width, canvas.height));
        if (text) {
          onScanRef.current(text);
          return;
        }
      }
      timer = window.setTimeout(scan, 200);
    };

    const start = async () => {
      if (!navigator.mediaDevices) {
        setError('Trình duyệt chỉ mở camera khi trang chạy bằng HTTPS hoặc localhost. Hãy gõ mã trên tem.');
        return;
      }
      try {
        const media = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
        if (isStopped) {
          media.getTracks().forEach((track) => track.stop());
          return;
        }
        stream = media;
        if (videoRef.current) {
          videoRef.current.srcObject = media;
          await videoRef.current.play();
        }
        scan();
      } catch {
        if (!isStopped) setError('Không mở được camera. Hãy cho phép dùng camera hoặc gõ mã trên tem.');
      }
    };
    start();

    return () => {
      isStopped = true;
      window.clearTimeout(timer);
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  if (error) return <p role="alert" className="p-4 rounded-lg bg-error/10 text-error text-sm">{error}</p>;
  return <video ref={videoRef} muted playsInline aria-label="Hình từ camera" className="w-full max-h-72 rounded-lg bg-black" />;
}
