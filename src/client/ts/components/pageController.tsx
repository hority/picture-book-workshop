import React, { useState } from 'react';
import { pictureBooksSelectors, pictureBooksActions } from '../states/pictureBooksState';
import { viewStateSelectors, viewStateActions } from '../states/viewState';
import { languageSelectors } from '../states/languageState';
import service from '../services/pictureBookService';
import { ConfirmModal } from './confirmModal';
import { useT } from '../i18n';

interface PageControllerProps {
}

export const PageController = (props: PageControllerProps) => {
    const viewMode = viewStateSelectors.useViewMode();
    const selectedBook = pictureBooksSelectors.useSelectedPictureBook();
    const currentPageIndex = viewStateSelectors.useCurrentPageIndex();
    const setCurrentPageIndex = viewStateActions.useSetCurrentPageIndex();
    const lang = languageSelectors.useLanguage();
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const [deletePageKey, setDeletePageKey] = useState<number | null>(null);
    const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
    const [showImagePreview, setShowImagePreview] = useState(false);
    const t = useT();
    const hidePageControls = (window as any).hide_page_controls;
    
    // Only show on picturebook view when a book is selected
    const shouldShow = viewMode === 'picturebook' && selectedBook;
    
    if (!shouldShow || !selectedBook) {
        return null;
    }

    const totalPages = selectedBook.pages.length;
    const currentPage = selectedBook.pages[currentPageIndex];
    const imageKey = currentPage.image_url || currentPage.imageUrl;
    
    // Determine page display text
    const getPageDisplayText = () => {
        if (currentPageIndex === 0) {
            return lang === 'ja' ? 'ひょうし' : 'Cover';
        }
        return lang === 'ja' ? `${currentPageIndex}ページ` : `Page ${currentPageIndex}`;
    };

    const scrollToPage = (pageIndex: number) => {
        const pageElement = document.querySelector(`[data-page-index="${pageIndex}"]`);
        if (pageElement) {
            pageElement.scrollIntoView({ 
                behavior: 'smooth',
                block: 'start'
            });
        }
    };

    const handlePreviousPage = () => {
        if (currentPageIndex > 0) {
            const newIndex = currentPageIndex - 1;
            setCurrentPageIndex(newIndex);
            scrollToPage(newIndex);
        }
    };

    const handleNextPage = () => {
        if (currentPageIndex < totalPages - 1) {
            const newIndex = currentPageIndex + 1;
            setCurrentPageIndex(newIndex);
            scrollToPage(newIndex);
        }
    };

    const handleAddPage = async (direction: 'before' | 'after') => {
        if (!selectedBook) return;
        const pageNumber = currentPageIndex;
        try {
            await service.createPage(selectedBook.key, pageNumber, direction);
            await refreshPictureBooks();
            const newIndex = direction === 'before' ? pageNumber : pageNumber + 1;
            setCurrentPageIndex(newIndex);
            scrollToPage(newIndex);
        } catch (e) {
            console.error(e);
            alert(t('ページの追加に失敗しました'));
        }
    };

    const handleDeletePage = async () => {
        if (!deletePageKey) return;
        try {
            await service.deletePage(deletePageKey);
            await refreshPictureBooks();
            const newTotal = selectedBook.pages.length - 1;
            setCurrentPageIndex(Math.min(currentPageIndex, newTotal - 1));
        } catch (e) {
            console.error(e);
            alert(t('ページの削除に失敗しました'));
        } finally {
            setShowDeleteConfirm(false);
            setDeletePageKey(null);
        }
    };

    return (
        <div className="bg-white border-t border-b shadow-sm">
            <div className="flex items-center justify-between px-4 py-3">
                {/* Previous column */}
                <div className="flex flex-col items-center justify-end pb-8 relative">
                    {!hidePageControls && (
                        <button
                            onClick={() => imageKey && setShowImagePreview(true)}
                            disabled={!imageKey}
                            className={`absolute -top-8 w-6 h-6 flex items-center justify-center rounded-full transition-colors ${
                                imageKey
                                    ? 'bg-blue-500 hover:bg-blue-600 text-white'
                                    : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                            }`}
                        >
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
                                <path d="M15.5 14h-.79l-.28-.27A6.471 6.471 0 0016 9.5 6.5 6.5 0 109.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28h.79l5 5-1.5 1.5-5-5zM9.5 14A4.5 4.5 0 119.5 5a4.5 4.5 0 010 9z"/>
                            </svg>
                        </button>
                    )}
                    <button
                        onClick={handlePreviousPage}
                        disabled={currentPageIndex <= 0}
                        className={`flex items-center justify-center w-10 h-10 rounded-full transition-colors ${
                            currentPageIndex > 0
                                ? 'bg-blue-500 hover:bg-blue-600 text-white'
                                : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                        }`}
                    >
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                            <path d="M15.41 7.41L14 6l-6 6 6 6 1.41-1.41L10.83 12z"/>
                        </svg>
                    </button>
                    {currentPageIndex > 0 && !hidePageControls && (
                        <button
                            onClick={() => handleAddPage('before')}
                            className="mt-2 w-6 h-6 flex items-center justify-center rounded-full bg-green-500 hover:bg-green-600 text-white"
                        >
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
                                <path d="M19 13H13V19H11V13H5V11H11V5H13V11H19V13Z"/>
                            </svg>
                        </button>
                    )}
                </div>

                {/* Page indicator */}
                <div className="flex-1 text-center">
                    <span className="text-sm text-gray-600 font-medium">
                        {getPageDisplayText()}
                    </span>
                    <div className="text-xs text-gray-400 mt-1">
                        {currentPageIndex + 1} / {totalPages}
                    </div>
                </div>

                {/* Next column */}
                <div className="flex flex-col items-center justify-end pb-8 relative">
                    {currentPageIndex > 0 && !hidePageControls && (
                        <button
                            onClick={() => { setDeletePageKey(selectedBook.pages[currentPageIndex].key); setShowDeleteConfirm(true); }}
                            className="absolute -top-8 w-6 h-6 flex items-center justify-center rounded-full bg-red-500 hover:bg-red-600 text-white"
                        >
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
                                <path d="M9 3V4H4V6H5V19C5 20.1 5.9 21 7 21H17C18.1 21 19 20.1 19 19V6H20V4H15V3H9ZM7 6H17V19H7V6Z"/>
                            </svg>
                        </button>
                    )}
                    <button
                        onClick={handleNextPage}
                        disabled={currentPageIndex >= totalPages - 1}
                        className={`flex items-center justify-center w-10 h-10 rounded-full transition-colors ${
                            currentPageIndex < totalPages - 1
                                ? 'bg-blue-500 hover:bg-blue-600 text-white'
                                : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                        }`}
                    >
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                            <path d="M10 6L8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z"/>
                        </svg>
                    </button>
                    {currentPageIndex > 0 && !hidePageControls && (
                        <button
                            onClick={() => handleAddPage('after')}
                            className="mt-2 w-6 h-6 flex items-center justify-center rounded-full bg-green-500 hover:bg-green-600 text-white"
                        >
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
                                <path d="M19 13H13V19H11V13H5V11H11V5H13V11H19V13Z"/>
                            </svg>
                        </button>
                    )}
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
            <ConfirmModal
                visible={showDeleteConfirm}
                message={t('このページを　けす?')}
                onConfirm={handleDeletePage}
                onCancel={() => setShowDeleteConfirm(false)}
            />
        </div>
    );
};
