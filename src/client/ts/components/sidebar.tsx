import React, { useEffect, useState } from 'react';
import { pictureBooksActions, pictureBooksSelectors } from '../states/pictureBooksState';
import { loginInfoSelectors } from '../states/userState';
import { viewStateActions, viewStateSelectors } from '../states/viewState';
import { MenuButton } from './menuButton';
import { useT } from '../i18n';
import { languageSelectors } from '../states/languageState';
import { LanguageToggle } from './LanguageToggle';
import { PictureBook } from '../types';

const resolveImageSrc = (raw?: string | null) => {
    if (!raw) {
        return undefined;
    }

    if (/^https?:|^\//.test(raw)) {
        return raw;
    }

    return `/api/image/${raw}.png`;
};

const getCoverImageUrl = (book: PictureBook) => {
    const coverPage = book.pages?.find((page) => String(page.page_number) === '0')
        ?? book.pages?.[0];

    return resolveImageSrc(coverPage?.image_url || coverPage?.imageUrl);
};

interface SidebarProps {
    onEditNameClick: () => void;
}

export const Sidebar = ({ onEditNameClick }: SidebarProps) => {
    const currentUser = loginInfoSelectors.useCurrentUser();
    const isAdmin = currentUser?.id === "admin";
    const books = pictureBooksSelectors.usePictureBooks();
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const selectedBookKey = pictureBooksSelectors.useSelectedPictureBookKey();
    const setSelectedBookKey = pictureBooksActions.useSetSelectedPictureBookKey();
    const setViewMode = viewStateActions.useSetViewMode();
    const viewMode = viewStateSelectors.useViewMode();
    const setSidebarVisible = viewStateActions.useSetSidebarVisible();
    const setAdminViewMode = viewStateActions.useSetAdminViewMode();
    const setCurrentPageIndex = viewStateActions.useSetCurrentPageIndex();
    const [showNewGuide, setShowNewGuide] = useState(false);
    const t = useT();
    const lang = languageSelectors.useLanguage();

    useEffect(() => {
        refreshPictureBooks();
    }, [refreshPictureBooks]);

    useEffect(() => {
        const hasSeen = localStorage.getItem('newBookGuideShown');
        if (!hasSeen && window.innerWidth < 768) {
            setShowNewGuide(true);
        }
    }, []);

    const handleMenuItemClick = (mode: string, bookKey?: number) => {
        if (mode === 'picturebook') {
            setViewMode('picturebook');
            setSelectedBookKey(bookKey);
            // Reset page index when switching books
            setCurrentPageIndex(0);
        } else {
            setViewMode(mode as any);
        }

        if (mode === 'new' && showNewGuide) {
            setShowNewGuide(false);
            localStorage.setItem('newBookGuideShown', 'true');
        }
        
        // Hide sidebar on mobile when item is clicked
        if (window.innerWidth < 768) {
            setSidebarVisible(false);
        }
    };

    const handleEditNameClick = () => {
        onEditNameClick();
    };

    return (
        <div className="flex flex-col bg-blue-800 text-white w-64 space-y-6 pt-7 px-2 text-lg h-screen-mobile">
            {/* Username section - always visible at top */}
            <div className="flex justify-between items-center px-2">
                <div className="flex items-center space-x-2">
                    <span className="text-sm md:text-base font-medium">
                        {lang === 'ja' ? `${currentUser?.name} さん` : `${currentUser?.name}`}
                    </span>
                    <button
                        onClick={handleEditNameClick}
                        className="p-1 rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-300 transition duration-200"
                        aria-label={t('ユーザー名を編集')}
                    >
                        <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                        </svg>
                    </button>
                </div>
                
                {/* Mobile close button */}
                <button
                    className="md:hidden p-2 rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-300"
                    onClick={() => setSidebarVisible(false)}
                    aria-label={t('めにゅーをとじる')}
                >
                    <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                </button>
            </div>
            <div className='flex-1 overflow-y-auto'>
                <MenuButton 
                    isActive={viewMode === 'chat'}
                    onClick={() => handleMenuItemClick('chat')}
                >
                    {t('AIと おはなしする')}
                </MenuButton>
                <MenuButton 
                    isActive={viewMode === 'imageonly'}
                    onClick={() => handleMenuItemClick('imageonly')}
                >
                    {t('AIで えをかく')}
                </MenuButton>
                <div className="relative">
                    <MenuButton
                        isActive={viewMode === 'new'}
                        onClick={() => handleMenuItemClick('new')}
                    >
                        {t('えほんを つくる')}
                    </MenuButton>
                    {showNewGuide && (
                        <div className="absolute left-1/2 -translate-x-1/2 top-full mt-2">
                            <div className="relative bg-yellow-300 border border-yellow-500 text-sm font-bold text-gray-800 p-2 rounded shadow-lg whitespace-nowrap">
                                {t('えほんを　つくろう！')}
                                <div className="absolute left-1/2 -translate-x-1/2 -top-4 w-0 h-0 border-l-8 border-l-transparent border-r-8 border-r-transparent border-b-8 border-b-yellow-300"></div>
                            </div>
                        </div>
                    )}
                </div>
                <div className="text-sm mt-2">{t('つくったえほん')}</div>
                <>
                    {books && books.map((book) => {
                        const coverImageUrl = getCoverImageUrl(book);
                        const placeholderInitial = book.title?.trim()?.[0];

                        return (
                            <div
                                key={book.key}
                                className={`${selectedBookKey == book.key ? 'bg-blue-500' : ''} block py-3 px-4 rounded transition duration-200 hover:bg-blue-700 hover:text-white cursor-pointer mb-2 border border-white flex items-center gap-3`}
                                onClick={() => handleMenuItemClick('picturebook', book.key)}
                            >
                                <div className="w-10 h-10 rounded-full overflow-hidden border border-white/40 bg-blue-700 flex items-center justify-center flex-shrink-0">
                                    {coverImageUrl ? (
                                        <img src={coverImageUrl} alt="" className="w-full h-full object-cover" />
                                    ) : (
                                        <span className="text-sm font-semibold text-blue-100">
                                            {placeholderInitial || '•'}
                                        </span>
                                    )}
                                </div>
                                <div className="flex-1 text-left leading-tight">
                                    <div className="text-base font-medium break-words">{book.title}</div>
                                </div>
                            </div>
                        );
                    })}
                </>
                {isAdmin && (
                    <button
                        onClick={() => {
                            setAdminViewMode('admin');
                        }}
                        className="mt-2 w-full bg-purple-500 hover:bg-purple-700 text-white font-bold py-4 px-6 rounded transition duration-200"
                    >
                        {t('管理画面')}
                    </button>
                )}
                <LanguageToggle />
                {currentUser?.is_magic_user && (
                    <a
                        href={`${(window as any).url_prefix || ''}/reuse-consent`}
                        className="mt-2 block w-full bg-blue-600 hover:bg-blue-700 text-white text-center font-bold py-3 px-4 rounded transition duration-200"
                    >
                        {t('保護者の作品利用設定')}
                    </a>
                )}
                <button
                    onClick={() => {
                        location.href = "./logout";
                    }}
                    className="mt-2 mb-2 w-full bg-red-500 hover:bg-red-700 text-white font-bold py-4 px-6 rounded transition duration-200"
                >
                    {t(currentUser?.is_magic_user ? '作者を変える' : 'ログアウト')}
                </button>
            </div>
        </div>
    )
}

