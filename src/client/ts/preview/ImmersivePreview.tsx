import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import BookFlipViewer from './BookFlipViewer';
import { Page } from './types';
import styles from './styles/immersivePreview.module.css';
import pictureBookService from '../services/pictureBookService';
import { useT } from '../i18n';

type Props = {
  open: boolean;
  pages: Page[];
  onClose: () => void;
};

const ImmersivePreview: React.FC<Props> = ({ open, pages, onClose }) => {
  const flipRef = useRef<any>(null);
  const [page, setPage] = useState(0);
  const [speechLoading, setSpeechLoading] = useState(false);
  const [playing, setPlaying] = useState(false);
    const [progress, setProgress] = useState(0);
    const t = useT();
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioCache = useRef<Map<number, string>>(new Map());
  const autoPlayNext = useRef(false);

  const stopAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setPlaying(false);
    setProgress(0);
  };

  const handlePageChange = (p: number) => {
    setPage(p);
    stopAudio();
  };

  const preloadAudio = async (index: number) => {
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
  };

  const playCurrent = async () => {
    const id = pages[page].id;
    if (playing) {
      stopAudio();
      return;
    }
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
        setPlaying(false);
        setProgress(0);
        if (page < pages.length - 1) {
          autoPlayNext.current = true;
          flipRef.current?.pageFlip().flipNext();
        }
      });
      await audio.play();
      setPlaying(true);
      preloadAudio(page + 1);
    } catch (e) {
      console.error('speech error', e);
      setSpeechLoading(false);
    }
  };

  useEffect(() => {
    if (autoPlayNext.current) {
      autoPlayNext.current = false;
      playCurrent();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page]);

  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      if (e.key === 'ArrowLeft') {
        stopAudio();
        flipRef.current?.pageFlip().flipPrev();
      }
      if (e.key === 'ArrowRight') {
        stopAudio();
        flipRef.current?.pageFlip().flipNext();
      }
    };
    document.documentElement.style.overflow = 'hidden';
    window.addEventListener('keydown', handleKey);
    return () => {
      window.removeEventListener('keydown', handleKey);
      document.documentElement.style.overflow = '';
    };
  }, [open, onClose]);

  useEffect(() => {
    const cache = audioCache.current;
    return () => {
      stopAudio();
      cache.forEach((url) => URL.revokeObjectURL(url));
    };
  }, []);

  if (!open) return null;

  return createPortal(
    <div className={styles.backdrop} role="dialog" aria-modal="true">
      <div className={styles.modal}>
        <header className={styles.header}>
            <div className={styles.indicator} aria-live="polite">
              {t('ぺーじ')} {page + 1}/{pages.length}
            </div>
            <button aria-label={t('とじる')} className={styles.closeButton} onClick={onClose}>
              {t('とじる')}
            </button>
          </header>
          <main className={styles.main}>
            <BookFlipViewer ref={flipRef} pages={pages} onPageChange={handlePageChange} />
          <div
            className={styles.progress}
            style={{ width: `${progress * 100}%`, display: playing ? 'block' : 'none' }}
          />
        </main>
        <footer className={styles.footer}>
            <button
              aria-label={t('まえへ')}
              className={styles.navButton}
              onClick={() => {
                stopAudio();
                flipRef.current?.pageFlip().flipPrev();
              }}
              disabled={page === 0}
              style={{ visibility: page > 0 ? 'visible' : 'hidden' }}
            >
              {t('まえへ')}
            </button>
            <button
              aria-label={t('よみあげ')}
              className={styles.navButton}
              onClick={playCurrent}
              disabled={speechLoading}
            >
              {speechLoading ? (
                <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                ></path>
              </svg>
            ) : playing ? (
              <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                <rect x="6" y="6" width="12" height="12" />
              </svg>
            ) : (
              <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                <path d="M14,3.23V5.29C16.89,6.15 19,8.83 19,12C19,15.17 16.89,17.84 14,18.7V20.77C18,19.86 21,16.28 21,12C21,7.72 18,4.14 14,3.23M16.5,12C16.5,10.23 15.5,8.71 14,7.97V16C15.5,15.29 16.5,13.76 16.5,12M3,9V15H7L12,20V4L7,9H3Z" />
              </svg>
            )}
          </button>
            <button
              aria-label={t('つぎへ')}
              className={styles.navButton}
              onClick={() => {
                stopAudio();
                flipRef.current?.pageFlip().flipNext();
              }}
              disabled={page === pages.length - 1}
              style={{ visibility: page < pages.length - 1 ? 'visible' : 'hidden' }}
            >
              {t('つぎへ')}
            </button>
          </footer>
        </div>
      </div>,
      document.body
    );
  };

export default ImmersivePreview;
