import React, { useEffect, useState, useRef } from 'react';
import { loginInfoSelectors } from '../states/userState';
import { UpdateNameModal } from './updateNameModal';
import { ImageCreationModal } from './imageCreationModal';
import { StoryEditModal } from './storyEditModal';
import { TitleEditModal } from './titleEditModal';
import { HeroEditModal } from './heroEditModal';
import { pictureBooksSelectors, pictureBooksActions } from '../states/pictureBooksState';
import { viewStateActions, viewStateSelectors } from '../states/viewState';
import pictureBookService from '../services/pictureBookService';
import { useT } from '../i18n';
import { languageSelectors } from '../states/languageState';
import { ConfirmModal } from './confirmModal';

interface MainWindowProps {
  onImageClick?: (pageKey: number) => void;
  setIsLoading?: (isLoading: boolean) => void;
}

export const MainWindow = (props: MainWindowProps) => {
  const { onImageClick, setIsLoading } = props;
  const currentUser = loginInfoSelectors.useCurrentUser();
  const selectedBook = pictureBooksSelectors.useSelectedPictureBook()!;
  const currentPageIndex = viewStateSelectors.useCurrentPageIndex();
  const touchStartXRef = useRef<number | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [showTitleEditModal, setShowTitleEditModal] = useState(false);
  const [showHeroEditModal, setShowHeroEditModal] = useState(false);
  const [showImageCreationModal, setShowImageCreationModal] = useState(false);
  const [showStoryEditModal, setShowStoryEditModal] = useState(false);
  const [imageCreationPageKey, setImageCreationPageKey] = useState<number | null>(null);
  const [imageCreationImageKey, setImageCreationImageKey] = useState<string | null>(null);
  const [storyEditPageKey, setStoryEditPageKey] = useState<number | null>(null);
  const [showImageClearConfirm, setShowImageClearConfirm] = useState(false);
  const [imageClearPageKey, setImageClearPageKey] = useState<number | null>(null);
  const [deletePageKey, setDeletePageKey] = useState<number | null>(null);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [showImagePreview, setShowImagePreview] = useState(false);
  const setCurrentPageIndex = viewStateActions.useSetCurrentPageIndex();
  const setLoadingState = viewStateActions.useSetLoading();
  const containerRef = useRef<HTMLDivElement>(null);
  const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
  const t = useT();
  const lang = languageSelectors.useLanguage();
  const hidePageControls = (window as any).hide_page_controls;

  useEffect(() => {
    if (currentUser?.name.startsWith("user")) {
      setShowModal(true);
    }
  }, [currentUser]);

  // Set up intersection observer to track current visible page
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        // Find the entry with the largest intersection ratio
        let mostVisibleEntry = entries[0];
        for (const entry of entries) {
          if (entry.intersectionRatio > mostVisibleEntry.intersectionRatio) {
            mostVisibleEntry = entry;
          }
        }

        // Update current page index if there's a visible page
        if (mostVisibleEntry.intersectionRatio > 0.5) {
          const pageIndex = parseInt(mostVisibleEntry.target.getAttribute('data-page-index') || '0');
          setCurrentPageIndex(pageIndex);
        }
      },
      {
        root: null,
        rootMargin: '-20% 0px -20% 0px', // Only consider pages in the middle 60% of viewport
        threshold: [0, 0.25, 0.5, 0.75, 1],
      }
    );

    // Observe all page elements
    const pageElements = document.querySelectorAll('[data-page-index]');
    pageElements.forEach((element) => observer.observe(element));

    return () => {
      observer.disconnect();
    };
  }, [selectedBook, setCurrentPageIndex]);

  useEffect(() => {
    const handler = (e: any) => {
      setStoryEditPageKey(e.detail.pageKey);
      setShowStoryEditModal(true);
    };
    window.addEventListener('openStoryEditor', handler);
    return () => window.removeEventListener('openStoryEditor', handler);
  }, []);


  // Get current page for mobile view
  const currentPage = selectedBook.pages[currentPageIndex];
  const storyEditPage = selectedBook.pages.find(page => page.key === storyEditPageKey);
  const isFirstPage = currentPageIndex === 0;
  const imageKey = currentPage.image_url || (currentPage as any).imageUrl;

  const handlePreviousPage = () => {
    if (currentPageIndex > 0) {
      setCurrentPageIndex(currentPageIndex - 1);
    }
  };

  const handleNextPage = () => {
    if (currentPageIndex < selectedBook.pages.length - 1) {
      setCurrentPageIndex(currentPageIndex + 1);
    }
  };

  const handleAddPage = async (direction: 'before' | 'after') => {
    if (!selectedBook) return;
    const pageNumber = currentPageIndex;
    setLoadingState(true);
    try {
      const page = await pictureBookService.createPage(selectedBook.key, pageNumber, direction);
      await refreshPictureBooks();
      const newIndex = direction === 'before' ? pageNumber : pageNumber + 1;
      setCurrentPageIndex(newIndex);
      setStoryEditPageKey(page.key);
      setShowStoryEditModal(true);
    } catch (e) {
      console.error(e);
      alert(t('ページの追加に失敗しました'));
    } finally {
      setLoadingState(false);
    }
  };

  const handleDeletePage = async () => {
    if (!deletePageKey) return;
    setLoadingState(true);
    try {
      await pictureBookService.deletePage(deletePageKey);
      await refreshPictureBooks();
      const newTotal = selectedBook.pages.length - 1;
      setCurrentPageIndex(Math.min(currentPageIndex, newTotal - 1));
    } catch (e) {
      console.error(e);
      alert(t('ページの削除に失敗しました'));
    } finally {
      setLoadingState(false);
      setShowDeleteConfirm(false);
      setDeletePageKey(null);
    }
  };

  const handleTouchStart = (e: React.TouchEvent) => {
    touchStartXRef.current = e.touches[0].clientX;
  };

  const handleTouchEnd = (e: React.TouchEvent) => {
    if (touchStartXRef.current == null) return;
    const diff = e.changedTouches[0].clientX - touchStartXRef.current;
    if (Math.abs(diff) > 50) {
      if (diff > 0) {
        handlePreviousPage();
      } else {
        handleNextPage();
      }
    }
    touchStartXRef.current = null;
  };

  const renderImageContent = (page: any) => {
    const key = page.image_url || page.imageUrl;
    return key ? (
      <img
        src={`./api/image/${key}.png`}
        alt="Image"
        onClick={() => handleCreateImage(page.key)}
        className="w-full h-full object-cover rounded cursor-pointer"
      />
    ) : (
      <div
        className="w-full h-full bg-gray-200 rounded flex items-center justify-center cursor-pointer"
        onClick={() => handleCreateImage(page.key)}
      >
        <span className="text-6xl text-gray-400">+</span>
      </div>
    );
  };

  // Handle image creation modal
  const handleCreateImage = (pageKey: number) => {
    setImageCreationPageKey(pageKey);
    const page = selectedBook.pages.find(p => p.key === pageKey);
    setImageCreationImageKey(page?.image_url || (page as any).imageUrl || null);
    setShowImageCreationModal(true);
  };

  // Handle story edit modal
  const handleEditStory = (pageKey: number) => {
    setStoryEditPageKey(pageKey);
    setShowStoryEditModal(true);
  };

  // Play story speech
  const [speechLoadingKey, setSpeechLoadingKey] = useState<number | null>(null);
  const [playingKey, setPlayingKey] = useState<number | null>(null);
  const [speechProgress, setSpeechProgress] = useState(0);
  const speechAudioRef = useRef<HTMLAudioElement | null>(null);

  const handlePlaySpeech = async (pageKey: number) => {
    // Stop currently playing audio if same key
    if (speechAudioRef.current && playingKey === pageKey) {
      speechAudioRef.current.pause();
      URL.revokeObjectURL(speechAudioRef.current.src);
      speechAudioRef.current = null;
      setPlayingKey(null);
      setSpeechProgress(0);
      return;
    }

    // Stop any previous audio
    if (speechAudioRef.current) {
      speechAudioRef.current.pause();
      URL.revokeObjectURL(speechAudioRef.current.src);
      speechAudioRef.current = null;
      setPlayingKey(null);
      setSpeechProgress(0);
    }

    setSpeechLoadingKey(pageKey);
    try {
      const blob = await pictureBookService.getPageSpeech(pageKey);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      speechAudioRef.current = audio;
      audio.addEventListener('loadedmetadata', () => {
        setSpeechProgress(1);
      });
      audio.addEventListener('timeupdate', () => {
        if (!audio.duration) return;
        setSpeechProgress((audio.duration - audio.currentTime) / audio.duration);
      });
      audio.addEventListener('ended', () => {
        URL.revokeObjectURL(url);
        speechAudioRef.current = null;
        setPlayingKey(null);
        setSpeechProgress(0);
      });
      await audio.play();
      setPlayingKey(pageKey);
    } catch (e) {
      console.error('speech error', e);
    } finally {
      setSpeechLoadingKey(null);
    }
  };



  // Handle image selection (carousel)
  const handleSelectImage = (pageKey: number) => {
    if (onImageClick) {
      onImageClick(pageKey);
    }
  };


  // Get loading setter function
  const getLoadingSetter = () => {
    return setIsLoading || setLoadingState;
  };

  // Request to clear image for a page
  const handleClearImage = (pageKey: number) => {
    setImageClearPageKey(pageKey);
    setShowImageClearConfirm(true);
  };

  const confirmClearImage = async () => {
    if (imageClearPageKey == null) return;
    const setLoading = getLoadingSetter();
    setLoading(true);
    try {
      await pictureBookService.updatePage(imageClearPageKey, { image_url: '' });
      await refreshPictureBooks();
    } finally {
      setLoading(false);
      setShowImageClearConfirm(false);
      setImageClearPageKey(null);
    }
  };

  const cancelClearImage = () => {
    setShowImageClearConfirm(false);
    setImageClearPageKey(null);
  };

  return (
    <div className="relative flex-1 flex flex-col h-full" ref={containerRef}>
      {/* Mobile layout */}
      <div className="md:hidden flex flex-col h-[calc(100svh-4rem)]">
        {currentPage && (
          <>
            {/* Image area and controls (60%) */}
            <div className="mobile-image-area flex flex-col">
              <div className="relative flex-1 flex flex-col">
                {/* Page indicator placed over the image */}
                <div className="absolute top-0 left-0 m-1 bg-white bg-opacity-90 rounded-lg p-1 shadow-sm text-xs">
                  <div className="font-medium text-gray-600">
                    {currentPageIndex === 0
                      ? (lang === 'ja' ? 'ひょうし' : 'Cover')
                      : lang === 'ja'
                        ? `${currentPageIndex}ページ`
                        : `Page ${currentPageIndex}`}
                  </div>
                  <div className="text-gray-400">
                    {currentPageIndex + 1} / {selectedBook.pages.length}
                  </div>
                </div>
                <div className="flex-1 flex flex-col">
                  {/* Image display with navigation */}
                  <div className="flex-1 min-h-0 flex items-center px-1">
                    {/* Previous page column */}
                    <div className="flex flex-col items-center mr-3">
                      {!hidePageControls && (
                        <button
                          onClick={() => imageKey && setShowImagePreview(true)}
                          disabled={!imageKey}
                          className={`mb-2 w-8 h-8 flex items-center justify-center rounded-full transition-colors ${
                            imageKey
                              ? 'bg-blue-500 hover:bg-blue-600 text-white'
                              : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                          }`}
                        >
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                            <path d="M15.5 14h-.79l-.28-.27A6.471 6.471 0 0016 9.5 6.5 6.5 0 109.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28h.79l5 5-1.5 1.5-5-5zM9.5 14A4.5 4.5 0 119.5 5a4.5 4.5 0 010 9z"/>
                          </svg>
                        </button>
                      )}
                      <button
                        onClick={handlePreviousPage}
                        disabled={currentPageIndex <= 0}
                        className={`flex items-center justify-center w-12 h-12 rounded-full transition-colors ${
                          currentPageIndex > 0
                            ? 'bg-blue-500 hover:bg-blue-600 text-white'
                            : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                        }`}
                      >
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                          <path d="M15.41 7.41L14 6l-6 6 6 6 1.41-1.41L10.83 12z"/>
                        </svg>
                      </button>
                      {!isFirstPage && !hidePageControls && (
                        <button
                          onClick={() => handleAddPage('before')}
                          className="mt-2 w-8 h-8 flex items-center justify-center rounded-full bg-green-500 hover:bg-green-600 text-white"
                        >
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                            <path d="M19 13H13V19H11V13H5V11H11V5H13V11H19V13Z" />
                          </svg>
                        </button>
                      )}
                    </div>

                    {/* Square image container */}
                    <div
                      className="flex-1 aspect-square max-h-full mx-3"
                      onTouchStart={handleTouchStart}
                      onTouchEnd={handleTouchEnd}
                    >
                      {renderImageContent(currentPage)}
                    </div>

                    {/* Next page column */}
                    <div className="flex flex-col items-center ml-3">
                      {!isFirstPage && !hidePageControls && (
                        <button
                          onClick={() => { setDeletePageKey(currentPage.key); setShowDeleteConfirm(true); }}
                          className="mb-2 w-8 h-8 flex items-center justify-center rounded-full bg-red-500 hover:bg-red-600 text-white"
                        >
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                            <path d="M9 3V4H4V6H5V19C5 20.1 5.9 21 7 21H17C18.1 21 19 20.1 19 19V6H20V4H15V3H9ZM7 6H17V19H7V6Z"/>
                          </svg>
                        </button>
                      )}
                      <button
                        onClick={handleNextPage}
                        disabled={currentPageIndex >= selectedBook.pages.length - 1}
                        className={`flex items-center justify-center w-12 h-12 rounded-full transition-colors ${
                          currentPageIndex < selectedBook.pages.length - 1
                            ? 'bg-blue-500 hover:bg-blue-600 text-white'
                            : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                        }`}
                      >
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                          <path d="M10 6L8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z"/>
                        </svg>
                      </button>
                      {!isFirstPage && !hidePageControls && (
                        <button
                          onClick={() => handleAddPage('after')}
                          className="mt-2 w-8 h-8 flex items-center justify-center rounded-full bg-green-500 hover:bg-green-600 text-white"
                        >
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                            <path d="M19 13H13V19H11V13H5V11H11V5H13V11H19V13Z" />
                          </svg>
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
              <div className="flex space-x-2 p-1">
                <button
                  onClick={() => handleCreateImage(currentPage.key)}
                  className="flex-1 bg-orange-500 hover:bg-orange-700 text-white font-bold py-2 px-3 rounded text-sm"
                >
                  {t('えを つくる')}
                </button>
                <button
                  onClick={() => handleSelectImage(currentPage.key)}
                  className="flex-1 bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-3 rounded text-sm"
                >
                  {t('えを えらぶ')}
                </button>
                {imageKey && (
                  <button
                    onClick={() => handleClearImage(currentPage.key)}
                    className="w-10 bg-red-500 hover:bg-red-700 text-white font-bold rounded flex items-center justify-center"
                    title="絵をクリア"
                  >
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 6h18M8 6v12m8-12v12M5 6l1 14a2 2 0 002 2h8a2 2 0 002-2l1-14M10 6V4h4v2" />
                    </svg>
                  </button>
                )}
              </div>
            </div>

            {/* Story area and controls (40%) */}
            <div className="mobile-story-area p-1 bg-gray-50 flex flex-col">
              {/* Story display */}
              <div className={`flex-1 bg-white p-1 rounded overflow-y-auto ${!isFirstPage ? 'mb-1' : ''}`}> 
                  {isFirstPage ? (
                    <div className="space-y-3">
                      {/* Title section */}
                      <div className="bg-gray-100 p-2 rounded flex flex-col">
                        <div className="text-xs text-gray-600 mb-1 font-bold">{t('だいめい')}</div>
                        <p className="text-base font-bold mb-2 flex-1">
                          {selectedBook.title}
                        </p>
                        <button
                          className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-3 rounded text-sm w-full"
                          onClick={() => setShowTitleEditModal(true)}
                        >
                          {t('だいめいを　かえる')}
                        </button>
                      </div>

                      {/* Hero section */}
                      <div className="bg-gray-100 p-2 rounded flex flex-col">
                        <div className="text-xs text-gray-600 mb-1 font-bold">{t('しゅじんこう')}</div>
                        <p className="text-base mb-2 flex-1">
                          {selectedBook.hero}
                        </p>
                        <button
                          className="bg-green-500 hover:bg-green-700 text-white font-bold py-2 px-3 rounded text-sm w-full"
                          onClick={() => setShowHeroEditModal(true)}
                        >
                          {t('しゅじんこうを　かえる')}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p
                      className="text-base overflow-auto whitespace-pre-wrap cursor-pointer hover:bg-blue-50 active:bg-blue-100 transition-colors border-2 border-dashed border-transparent hover:border-blue-300 rounded p-1"
                      onClick={() => handleEditStory(currentPage.key)}
                      title={t('クリックしてお話を変える')}
                    >
                      {currentPage.story}
                    </p>
                  )}
              </div>

              {/* Story edit button (only for non-first pages) */}
              {!isFirstPage && (
                <div className="flex flex-col space-y-1">
                  <div className="flex space-x-2">
                    <button
                      onClick={() => handleEditStory(currentPage.key)}
                      className="flex-1 bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-3 rounded transition duration-200 text-base"
                    >
                      {t('おはなしを　かえる')}
                    </button>
                    <button
                      onClick={() => handlePlaySpeech(currentPage.key)}
                      disabled={speechLoadingKey === currentPage.key}
                      className="w-12 bg-gray-200 hover:bg-gray-300 disabled:opacity-50 rounded flex items-center justify-center"
                    >
                      {speechLoadingKey === currentPage.key ? (
                        <svg className="animate-spin h-5 w-5" fill="none" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                      ) : playingKey === currentPage.key ? (
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                          <rect x="6" y="6" width="12" height="12" />
                        </svg>
                      ) : (
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                          <path d="M14,3.23V5.29C16.89,6.15 19,8.83 19,12C19,15.17 16.89,17.84 14,18.7V20.77C18,19.86 21,16.28 21,12C21,7.72 18,4.14 14,3.23M16.5,12C16.5,10.23 15.5,8.71 14,7.97V16C15.5,15.29 16.5,13.76 16.5,12M3,9V15H7L12,20V4L7,9H3Z" />
                        </svg>
                      )}
                    </button>
                  </div>
                  {playingKey === currentPage.key && (
                    <div className="h-1 bg-gray-200 rounded">
                      <div className="h-full bg-blue-500 rounded" style={{ width: `${speechProgress * 100}%` }} />
                    </div>
                  )}
                </div>
              )}
            </div>
          </>
        )}
      </div>

      {/* Desktop layout (unchanged) */}
      <div className="hidden md:block">
        <div className="flex flex-col space-y-4 p-4">
          <>
            {selectedBook.pages.map((page, i) => (
              <div 
                key={page.page_number}
                data-page-index={i}
                className="flex flex-col space-y-4 md:flex-row md:space-y-0 md:space-x-4 md:max-w-4xl"
              >
                <div className="w-full md:w-1/2 md:max-w-md">
                  {/* Image display */}
                  <div className="mb-2">
                    {page.image_url && (
                      <img
                        src={`./api/image/${page.image_url}.png`}
                        alt="Image"
                        onClick={() => handleCreateImage(page.key)}
                        className="w-full aspect-square object-cover rounded cursor-pointer hover:opacity-80 transition-opacity"
                      />
                    )}
                    {!page.image_url && (
                      <div
                        className="w-full aspect-square bg-gray-200 rounded flex items-center justify-center cursor-pointer hover:opacity-80 transition-opacity"
                        onClick={() => handleCreateImage(page.key)}
                      >
                        <span className="text-6xl text-gray-400">+</span>
                      </div>
                    )}
                  </div>
                  
                  {/* Action buttons */}
                  <div className="flex space-x-2">
                    <button
                      onClick={() => handleCreateImage(page.key)}
                      className="flex-1 bg-orange-500 hover:bg-orange-700 text-white font-bold py-3 px-6 rounded transition duration-200"
                    >
                      {t('えを つくる')}
                    </button>
                    <button
                      onClick={() => handleSelectImage(page.key)}
                      className="flex-1 bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-6 rounded transition duration-200"
                    >
                    {t('えを えらぶ')}
                    </button>
                    {page.image_url && (
                      <button
                        onClick={() => handleClearImage(page.key)}
                        className="w-12 bg-red-500 hover:bg-red-700 text-white font-bold rounded flex items-center justify-center"
                        title="絵をクリア"
                      >
                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 6h18M8 6v12m8-12v12M5 6l1 14a2 2 0 002 2h8a2 2 0 002-2l1-14M10 6V4h4v2" />
                        </svg>
                      </button>
                    )}
                  </div>
                </div>
                
                <div className="w-full space-y-2 md:w-1/2 md:max-w-md">
                  {i == 0 && (
                    <div className="space-y-2 h-full">
                      <div className="bg-white p-4 rounded flex flex-col" style={{height: 'calc(50% - 4px)'}}>
                        <div className="text-sm text-gray-600 mb-2 font-bold">{t('だいめい')}</div>
                        <p className="overflow-auto whitespace-pre-wrap text-xl mb-4 flex-1">
                          {selectedBook.title}
                        </p>
                        <div className="mt-auto">
                          <button
                            className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-6 rounded transition duration-200 cursor-pointer text-center w-full"
                            onClick={() => setShowTitleEditModal(true)}
                          >
                            {t('だいめいを　かえる')}
                          </button>
                        </div>
                      </div>
                      <div className="bg-white p-4 rounded flex flex-col" style={{height: 'calc(50% - 4px)'}}>
                        <div className="text-sm text-gray-600 mb-2 font-bold">{t('しゅじんこう')}</div>
                        <p className="overflow-auto whitespace-pre-wrap text-xl mb-4 flex-1">
                          {selectedBook.hero}
                        </p>
                        <div className="mt-auto">
                          <button
                            className="bg-green-500 hover:bg-green-700 text-white font-bold py-3 px-6 rounded transition duration-200 cursor-pointer text-center w-full"
                            onClick={() => setShowHeroEditModal(true)}
                          >
                            {t('しゅじんこうを　かえる')}
                          </button>
                        </div>
                      </div>
                    </div>
                  )}                  {i != 0 && (
                    <div className="bg-white p-4 rounded flex flex-col h-full">
                      <div className="text-sm text-gray-600 mb-2 font-bold">{lang === 'ja' ? `${i}ページ` : `Page ${i}`}</div>
                      <p 
                        className="overflow-auto whitespace-pre-wrap text-xl mb-4 flex-1 cursor-pointer hover:bg-blue-50 active:bg-blue-100 transition-colors border-2 border-dashed border-transparent hover:border-blue-300 rounded p-2"
                        onClick={() => handleEditStory(page.key)}
                        title={t('クリックしてお話を変える')}
                      >
                        {page.story}
                      </p>
                      <div className="flex flex-col space-y-1 mt-auto">
                        <div className="flex space-x-2">
                          <button
                            onClick={() => handleEditStory(page.key)}
                            className="flex-1 bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-6 rounded transition duration-200 text-center"
                          >
                            {t('おはなしを　かえる')}
                          </button>
                          <button
                            onClick={() => handlePlaySpeech(page.key)}
                            disabled={speechLoadingKey === page.key}
                            className="w-12 bg-gray-200 hover:bg-gray-300 disabled:opacity-50 rounded flex items-center justify-center"
                          >
                            {speechLoadingKey === page.key ? (
                              <svg className="animate-spin h-5 w-5" fill="none" viewBox="0 0 24 24">
                                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                              </svg>
                            ) : playingKey === page.key ? (
                              <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                                <rect x="6" y="6" width="12" height="12" />
                              </svg>
                            ) : (
                              <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                                <path d="M14,3.23V5.29C16.89,6.15 19,8.83 19,12C19,15.17 16.89,17.84 14,18.7V20.77C18,19.86 21,16.28 21,12C21,7.72 18,4.14 14,3.23M16.5,12C16.5,10.23 15.5,8.71 14,7.97V16C15.5,15.29 16.5,13.76 16.5,12M3,9V15H7L12,20V4L7,9H3Z" />
                              </svg>
                            )}
                          </button>
                        </div>
                        {playingKey === page.key && (
                          <div className="h-1 bg-gray-200 rounded">
                            <div className="h-full bg-blue-500 rounded" style={{ width: `${speechProgress * 100}%` }} />
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </>
        </div>
      </div>


      {showImagePreview && imageKey && (
        <div
          className="fixed inset-0 bg-black bg-opacity-75 flex items-center justify-center z-50"
          onClick={() => setShowImagePreview(false)}
        >
          <div className="flex flex-col items-center">
            <img
              src={`./api/image/${imageKey}.png`}
              alt="Preview"
              className="max-w-full max-h-full"
            />
            <div className="text-white opacity-70 text-sm mt-2 select-none">
              {t('タップして　とじる')}
            </div>
          </div>
        </div>
      )}

      {/* Modals */}
      <UpdateNameModal
        visible={showModal}
        onClose={() => setShowModal(false)}
      />
      
      <ImageCreationModal
        visible={showImageCreationModal}
        onClose={() => {
          setShowImageCreationModal(false);
          setImageCreationImageKey(null);
        }}
        pageKey={imageCreationPageKey}
        defaultImage={imageCreationImageKey ? `./api/image/${imageCreationImageKey}.png` : null}
        editingImageKey={imageCreationImageKey}
        onImageCreated={() => {
          refreshPictureBooks();
        }}
        setIsLoading={getLoadingSetter()}
      />
      
      <StoryEditModal
        visible={showStoryEditModal}
        onClose={() => setShowStoryEditModal(false)}
        pageKey={storyEditPageKey}
        currentStory={storyEditPage?.story || ''}
        setIsLoading={getLoadingSetter()}
      />
      
      <TitleEditModal
        visible={showTitleEditModal}
        onClose={() => setShowTitleEditModal(false)}
        bookKey={selectedBook.key}
        currentTitle={selectedBook.title}
        setIsLoading={getLoadingSetter()}
      />
      
      <HeroEditModal
        visible={showHeroEditModal}
        onClose={() => setShowHeroEditModal(false)}
        bookKey={selectedBook.key}
        currentHero={selectedBook.hero}
        setIsLoading={getLoadingSetter()}
      />

      <ConfirmModal
        visible={showImageClearConfirm}
        message={t('このえを　けしても　いい？')}
        onConfirm={confirmClearImage}
        onCancel={cancelClearImage}
      />
      <ConfirmModal
        visible={showDeleteConfirm}
        message={t('このページを　けす?')}
        onConfirm={handleDeletePage}
        onCancel={() => setShowDeleteConfirm(false)}
      />
    </div>
  );
};
