import React, { useState, useEffect, useRef } from 'react';
import HTMLFlipBook from 'react-pageflip';
import clsx from 'clsx';
import { Page } from './types';
import styles from './styles/bookPage.module.css';
import { useT } from '../i18n';

type Props = {
  pages: Page[];
  onPageChange?: (page: number) => void;
};

  const BookFlipViewer = React.forwardRef<any, Props>(({ pages, onPageChange }, ref) => {
    const [current, setCurrent] = useState(0);
    const [dims, setDims] = useState({ width: 0, height: 0 });
    const containerRef = useRef<HTMLDivElement>(null);
    const t = useT();

  useEffect(() => {
    const parent = containerRef.current?.parentElement;
    if (!parent) return;

    const calc = () => {
      const rect = parent.getBoundingClientRect();
      const style = getComputedStyle(parent);
      const paddingX =
        parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
      const paddingY =
        parseFloat(style.paddingTop) + parseFloat(style.paddingBottom);
      const width = rect.width - paddingX;
      const height = rect.height - paddingY;
      const marginX = 64; // allow side space for book shadows
      const size = Math.min(width - marginX, height);
      setDims({ width: size, height });
    };

    calc();
    const observer = new ResizeObserver(calc);
    observer.observe(parent);
    window.addEventListener('resize', calc);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', calc);
    };
  }, []);


  const handleFlip = (e: any) => {
    setCurrent(e.data);
    onPageChange?.(e.data);
  };

  const resolveSrc = (p: Page | any): string | undefined => {
    const raw = p.imageUrl || p.image_url;
    if (!raw) return undefined;
    if (/^https?:|^\//.test(raw)) return raw;
    return `/api/image/${raw}.png`;
  };

  useEffect(() => {
    const preload = (index: number) => {
      if (index >= 0 && index < pages.length) {
        const img = new Image();
        const src = resolveSrc(pages[index]);
        if (src) img.src = src;
      }
    };
    preload(current - 1);
    preload(current + 1);
  }, [current, pages]);

  return (
    <div ref={containerRef} className={styles.viewer}>
      <div className={clsx(styles.bookArea, current === 0 && styles.cover)}>
        <HTMLFlipBook
          ref={ref as any}
          style={{}}
          width={dims.width}
          height={dims.height}
          startPage={0}
          size="stretch"
          minWidth={dims.width}
          maxWidth={dims.width}
          minHeight={dims.height}
          maxHeight={dims.height}
          drawShadow={true}
          maxShadowOpacity={0.5}
          flippingTime={1000}
          startZIndex={1}
          showPageCorners={true}
          showCover={false}
          mobileScrollSupport={true}
          useMouseEvents={true}
          clickEventForward={true}
          swipeDistance={30}
          usePortrait={true}
          disableFlipByClick={false}
          autoSize={true}
          onFlip={handleFlip}
          className={clsx(styles.flipBook)}
        >
          {pages.map((p, i) => {
            const src = resolveSrc(p);
            const isCover = i === 0;
            return (
              <div key={p.id} className={styles.page}>
                <div className={styles.imageWrapper}>
                  {src && <img src={src} loading="lazy" alt="" className={styles.image} />}
                </div>
                <div
                  className={clsx(
                    styles.textWrapper,
                    isCover && styles.coverTextWrapper
                  )}
                >
                  <div className={clsx(isCover && styles.coverTitle)}>{p.text}</div>
                    {isCover && p.author && (
                      <div className={styles.author}>{t('さく:')}{p.author}</div>
                    )}
                </div>
              </div>
            );
          })}
        </HTMLFlipBook>
      </div>
    </div>
  );
});

BookFlipViewer.displayName = 'BookFlipViewer';

export default BookFlipViewer;
