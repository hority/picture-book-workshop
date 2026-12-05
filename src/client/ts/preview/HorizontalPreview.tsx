import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Page } from './types';
import styles from './styles/horizontalPreview.module.css';
import pictureBookService from '../services/pictureBookService';
import { useT } from '../i18n';

type Props = {
  open: boolean;
  pages: Page[];
  onClose: () => void;
};

const MIN_FONT_SIZE = 18;
const MAX_FONT_SIZE = 48;
const STEP = 2;

const HorizontalPreview: React.FC<Props> = ({ open, pages, onClose }) => {
  const [page, setPage] = useState(0);
  const [speechLoading, setSpeechLoading] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [fontSize, setFontSize] = useState(30);
  const [progress, setProgress] = useState(0);
  const [autoReadEnabled, setAutoReadEnabled] = useState(false);
  const t = useT();

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioCache = useRef<Map<number, string>>(new Map());
  const autoReadRef = useRef(false);
  const autoReadEnabledRef = useRef(autoReadEnabled);

  const stopAudio = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    autoReadRef.current = false;
    setPlaying(false);
    setProgress(0);
  }, []);


  useEffect(() => {
    autoReadEnabledRef.current = autoReadEnabled;
    if (!autoReadEnabled) autoReadRef.current = false;
  }, [autoReadEnabled]);

  const resolveSrc = (p: Page | any): string | undefined => {
    const raw = p.imageUrl || p.image_url;
    if (!raw) return undefined;
    if (/^https?:|^\//.test(raw)) return raw;
    return `/api/image/${raw}.png`;
  };

  const preloadAudio = useCallback(async (index: number) => {
    if (index < 0 || index >= pages.length) return;
    const id = pages[index].id;
    if (audioCache.current.has(id)) return;
    try {
      const blob = await pictureBookService.getPageSpeech(id);
      const url = URL.createObjectURL(blob);
      audioCache.current.set(id, url);
    } catch (e) {
      console.error('speech preload error', e);
    }
  }, [pages]);

  const playPage = useCallback(async (pageIndex: number) => {
    const id = pages[pageIndex].id;
    try {
      let url = audioCache.current.get(id);
      if (!url) {
        setSpeechLoading(true);
        const blob = await pictureBookService.getPageSpeech(id);
        url = URL.createObjectURL(blob);
        audioCache.current.set(id, url);
        setSpeechLoading(false);
      }
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.addEventListener('timeupdate', () => {
        if (!audio.duration) return;
        setProgress((audio.duration - audio.currentTime) / audio.duration);
      });
      audio.addEventListener('ended', () => {
        if (autoReadRef.current && autoReadEnabledRef.current && pageIndex < pages.length - 1) {
          setPage(pageIndex + 1);
          setPlaying(false);
          setProgress(0);
          return;
        }
        autoReadRef.current = false;
        setPlaying(false);
        setProgress(0);
      });
      await audio.play();
      setPlaying(true);
      preloadAudio(pageIndex + 1);
    } catch (e) {
      console.error('speech error', e);
      setSpeechLoading(false);
    }
  }, [pages, preloadAudio]);

  const playCurrent = () => {
    if (playing) {
      stopAudio();
      return;
    }
    autoReadRef.current = autoReadEnabledRef.current;
    void playPage(page);
  };

  const goPrev = useCallback(() => {
    if (page === 0) return;
    stopAudio();
    setPage((prev) => prev - 1);
  }, [page, stopAudio]);

  const goNext = useCallback(() => {
    if (page >= pages.length - 1) return;
    stopAudio();
    setPage((prev) => prev + 1);
  }, [page, pages.length, stopAudio]);

  useEffect(() => {
    if (!autoReadRef.current || playing) return;
    void playPage(page);
  }, [page, playing, playPage]);

  useEffect(() => {
    if (!open) return;

    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      if (e.key === 'ArrowLeft') goPrev();
      if (e.key === 'ArrowRight') goNext();
    };

    document.documentElement.style.overflow = 'hidden';
    window.addEventListener('keydown', handleKey);

    return () => {
      window.removeEventListener('keydown', handleKey);
      document.documentElement.style.overflow = '';
    };
  }, [goNext, goPrev, onClose, open]);

  useEffect(() => {
    const cache = audioCache.current;
    return () => {
      stopAudio();
      cache.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [stopAudio]);

  if (!open || pages.length === 0) return null;

  const currentPage = pages[page];

  return createPortal(
    <div className={styles.backdrop} role="dialog" aria-modal="true">
      <div className={styles.container}>
        <main className={styles.main}>
          <section className={styles.imagePane}>
            {resolveSrc(currentPage) ? (
              <img className={styles.image} src={resolveSrc(currentPage)} alt={currentPage.text} />
            ) : (
              <div className={styles.imageFallback} />
            )}
          </section>

          <section className={styles.textPane}>
            <p className={styles.text} style={{ fontSize: `${fontSize}px` }}>
              {currentPage.text}
            </p>
          </section>
        </main>

        <footer className={styles.footer}>
          <div className={styles.footerControls}>
            <button aria-label={t('とじる')} className={styles.footerButton} onClick={onClose}>
              {t('とじる')}
            </button>

            <div className={styles.indicator} aria-live="polite">
              {t('ぺーじ')} {page + 1}/{pages.length}
            </div>

            <button
              className={styles.footerButton}
              aria-label={t('ちいさく')}
              onClick={() => setFontSize((size) => Math.max(MIN_FONT_SIZE, size - STEP))}
            >
              A-
            </button>
            <button
              className={styles.footerButton}
              aria-label={t('おおきく')}
              onClick={() => setFontSize((size) => Math.min(MAX_FONT_SIZE, size + STEP))}
            >
              A+
            </button>

            <button aria-label={t('まえへ')} className={styles.footerButton} onClick={goPrev} disabled={page === 0}>
              {t('まえへ')}
            </button>

            <button aria-label={t('よみあげ')} className={styles.footerButton} onClick={playCurrent} disabled={speechLoading}>
              {speechLoading ? t('じゅんびしています') : playing ? t('とめる') : t('よみあげ')}
            </button>

            <button
              aria-label={t('つぎへ')}
              className={styles.footerButton}
              onClick={goNext}
              disabled={page === pages.length - 1}
            >
              {t('つぎへ')}
            </button>
          </div>
          <label className={styles.autoReadOption}>
            <input
              type="checkbox"
              checked={autoReadEnabled}
              onChange={(e) => setAutoReadEnabled(e.target.checked)}
            />
            <span>{t('つぎのぺーじをじどうでよみあげる')}</span>
          </label>
        </footer>
        <div className={styles.progress} style={{ width: `${progress * 100}%`, display: playing ? 'block' : 'none' }} />
      </div>
    </div>,
    document.body
  );
};

export default HorizontalPreview;
