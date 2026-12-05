import React, { useEffect, useState } from 'react';
import { Sidebar } from './components/sidebar';
import { MainWindow } from './components/mainwindow';
import { currentUserActions, loginInfoSelectors } from './states/userState';
import Admin from './components/admin';
import { viewStateActions, viewStateSelectors } from './states/viewState';
import ChatWindow from './components/chatwindow';
import { HamburgerMenu } from './components/hamburgerMenu';
import NewBookForm from './components/newbookform';
import { InlinePromptInput } from './components/inlinePromptInput';
import { PageController } from './components/pageController';
import LoadingIndicator from './components/loading';
import service from './services/pictureBookService';
import { pictureBooksActions, pictureBooksSelectors } from './states/pictureBooksState';
import { chatMessagesActions, chatMessagesSelectors, defaultAssistantMessage } from './states/chatState';
import { PrintSelectionModal } from './components/printSelectionModal';
import { Carousel } from './components/carousel';
import { ImageOnlyView } from './components/imageOnlyView';
import { UpdateNameModal } from './components/updateNameModal';
import languageService from './services/languageService';
import { languageActions, languageSelectors } from './states/languageState';
import { useT } from './i18n';

export const AdminSwitcher = () => {
    const refreshCurrentUser = currentUserActions.useRefreshCurrentUser();
    const currentUser = loginInfoSelectors.useCurrentUser();
    const isAdmin = currentUser?.id === "admin";
    const viewMode = viewStateSelectors.useViewMode();
    const adminViewMode = viewStateSelectors.useAdminViewMode();
    const sidebarVisible = viewStateSelectors.useSidebarVisible();
    const toggleSidebar = viewStateActions.useToggleSidebar();
    const setSidebarVisible = viewStateActions.useSetSidebarVisible();
    const setAdminViewMode = viewStateActions.useSetAdminViewMode();
    const isLoading = viewStateSelectors.useLoading();
    const setIsLoading = viewStateActions.useSetLoading();
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const chatMessages = chatMessagesSelectors.useChatMessages();
    const refreshChatMessages = chatMessagesActions.useRefreshChatMessages();
    const setChatMessages = chatMessagesActions.useSetChatMessages();
    const [imageKey, setImageKey] = useState<string | null>(null);
    const [isCarouselVisible, setIsCarouselVisible] = useState(false);
    const [selectedPageKey, setSelectedPageKey] = useState<number | null>(null);
    const [isPrintModalOpen, setIsPrintModalOpen] = useState(false);
    const [isUpdateNameModalOpen, setIsUpdateNameModalOpen] = useState(false);
    const [loadingMessage, setLoadingMessage] = useState<string | undefined>(undefined);
    const [showCancel, setShowCancel] = useState(false);
    const selectedBook = pictureBooksSelectors.useSelectedPictureBook();
    const isBookComplete = selectedBook?.is_complete;
    const [showMenuGuide, setShowMenuGuide] = useState(false);
    const t = useT();
    const setLanguage = languageActions.useSetLanguage();
    const lang = languageSelectors.useLanguage();

    const handleHamburgerClick = () => {
        toggleSidebar();
        if (showMenuGuide) {
            setShowMenuGuide(false);
            localStorage.setItem('menuGuideShown', 'true');
        }
    };

    useEffect(() => {
        (async () => {
            await refreshCurrentUser();
        })();
    } , [refreshCurrentUser]);

    // Show guide balloon near hamburger menu on first visit for mobile users
    useEffect(() => {
        const hasSeen = localStorage.getItem('menuGuideShown');
        if (!hasSeen && window.innerWidth < 768) {
            setShowMenuGuide(true);
        }
    }, []);

    useEffect(() => {
        (async () => {
            const lang = await languageService.getLanguage();
            setLanguage(lang);
            setChatMessages([{ role: 'assistant', content: defaultAssistantMessage[lang] }]);
        })();
    }, [setLanguage, setChatMessages]);

    // Hide sidebar when clicking outside on mobile
    useEffect(() => {
        const handleResize = () => {
            if (window.innerWidth >= 768) {
                setSidebarVisible(true); // Always show on desktop
            } else {
                setSidebarVisible(false); // Hide by default on mobile
            }
        };

        // Set initial state
        handleResize();

        // Listen for window resize
        window.addEventListener('resize', handleResize);

        return () => window.removeEventListener('resize', handleResize);
    }, [setSidebarVisible]);

    // Manage polling and timeout for loading indicator
    useEffect(() => {
        let pollId: NodeJS.Timeout | undefined;
        let cancelTimer: NodeJS.Timeout | undefined;

        if (isLoading) {
            const pages = selectedBook?.pages.length || 0;
            const images = selectedBook?.pages.filter(p => p.image_url).length || 0;
            localStorage.setItem('loadingInfo', JSON.stringify({ start: Date.now(), pages, images }));

            const poll = async () => {
                await refreshPictureBooks();
            };
            poll();
            pollId = setInterval(poll, 10000);

            cancelTimer = setTimeout(() => setShowCancel(true), 120000);
        } else {
            localStorage.removeItem('loadingInfo');
            setShowCancel(false);
        }

        return () => {
            if (pollId) clearInterval(pollId);
            if (cancelTimer) clearTimeout(cancelTimer);
        };
    }, [isLoading, selectedBook, refreshPictureBooks]);

    // Check completion or timeout when picturebook data updates
    useEffect(() => {
        if (!isLoading) return;
        const infoStr = localStorage.getItem('loadingInfo');
        if (!infoStr) return;
        const info = JSON.parse(infoStr);
        const pages = selectedBook?.pages.length || 0;
        const images = selectedBook?.pages.filter(p => p.image_url).length || 0;
        if (pages > info.pages || images > info.images) {
            setIsLoading(false);
            localStorage.removeItem('loadingInfo');
        } else if (Date.now() - info.start > 120000) {
            setIsLoading(false);
            localStorage.removeItem('loadingInfo');
        }
    }, [selectedBook, isLoading, setIsLoading]);

    // Refresh when returning from background
    useEffect(() => {
        const handleVisibility = () => {
            if (!document.hidden && isLoading) {
                refreshPictureBooks();
            }
        };
        document.addEventListener('visibilitychange', handleVisibility);
        return () => document.removeEventListener('visibilitychange', handleVisibility);
    }, [isLoading, refreshPictureBooks]);

    // Image generation processing function
    const handleImageGeneration = async (pageKey: number | null, prompt: string) => {
        if (!prompt.trim()) {
            return;
        }

        setIsLoading(true);
        try {
            if (pageKey) {
                // 絵本のページ用画像生成
                await service.updatePage(pageKey, { prompt: prompt.trim() });
                await service.createImage(pageKey, { prompt: prompt.trim() });
                await refreshPictureBooks();
            } else {
                // 単一画像モードは既存画像があれば編集APIを使い、
                // プロンプト内容に応じて「編集」または「新規生成」をモデルに委ねる
                const result = await service.createSingleImage({ prompt: prompt.trim() }, imageKey || undefined);
                setImageKey(result.key);
            }
        } catch (error) {
            console.error('Image generation error:', error);
            alert(t('画像の生成中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
        } finally {
            setIsLoading(false);
        }
    };

    // Chat generation processing function
    const handleChatGeneration = async (prompt: string) => {
        if (!prompt.trim()) {
            return;
        }

        setIsLoading(true);
        try {
            const newMessages = [...chatMessages, {
                role: 'user' as const,
                content: prompt.trim()
            }];
            await refreshChatMessages(newMessages);
        } catch (error) {
            console.error('Chat generation error:', error);
            alert(t('チャットの送信中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
        } finally {
            setIsLoading(false);
        }
    };

    // Handle page image update for picturebook mode
    const handlePageImageUpdate = async (pageKey: number, imageKey: string) => {
        setIsLoading(true);
        try {
            await service.updatePage(pageKey, { image_url: imageKey });
            await refreshPictureBooks();
        } catch (error) {
            console.error('Page image update error:', error);
            alert(t('ページ画像の更新中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
        } finally {
            setIsLoading(false);
        }
    };

    // Print functionality
    const executePrint = async (orientation: 'portrait' | 'landscape', color: string) => {
        if (!selectedBook) return;
        const query = `?borderColor=${encodeURIComponent(color)}`;
        const pdfUrl = orientation === 'portrait'
            ? `./api/picturebook/${selectedBook.key}.pdf${query}`
            : `./api/picturebook/${selectedBook.key}-landscape.pdf${query}`;

        setIsLoading(true);
        try {
            const response = await fetch(pdfUrl);
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);

            const link = document.createElement('a');
            link.href = url;
            link.download = `${selectedBook.title}${orientation === 'landscape' ? (lang === 'ja' ? '-横' : '-landscape') : ''}.pdf`;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            window.URL.revokeObjectURL(url);
        } finally {
            setIsLoading(false);
        }
    };

    const handlePrintButtonClick = () => {
        setIsPrintModalOpen(true);
    };



    if(!currentUser) {
        return <div>Loading...</div>
    }

    return (
        <div className="flex h-screen-mobile bg-gray-100">
            <LoadingIndicator
                visible={isLoading}
                message={loadingMessage}
                showCancel={showCancel}
                onCancel={() => setIsLoading(false)}
            />
            {isAdmin && adminViewMode === 'admin' && (<>
                <Admin />
            </>)}
            {(!isAdmin || adminViewMode === 'general') && (<>
                {/* Mobile overlay when sidebar is visible */}
                {sidebarVisible && (
                    <div 
                        className="fixed inset-0 bg-black bg-opacity-50 z-20 md:hidden"
                        onClick={() => setSidebarVisible(false)}
                    />
                )}
                
                {/* Sidebar */}
                <div className={`
                    ${sidebarVisible ? 'translate-x-0' : '-translate-x-full'}
                    fixed md:static md:translate-x-0
                    w-64 h-screen-mobile z-30
                    transition-transform duration-300 ease-in-out
                `}>
                    <Sidebar 
                        onEditNameClick={() => {
                            // On mobile, close sidebar first, then show modal after transition
                            if (window.innerWidth < 768) {
                                setSidebarVisible(false);
                                // Wait for sidebar close transition to complete (300ms)
                                setTimeout(() => {
                                    setIsUpdateNameModalOpen(true);
                                }, 300);
                            } else {
                                // On desktop, show modal immediately
                                setIsUpdateNameModalOpen(true);
                            }
                        }}
                    />
                </div>

                {/* Main content area */}
                <div className="flex-1 flex flex-col">
                    {/* Header - always visible */}
                    <div className="app-header bg-white border-b border-gray-200 p-4 flex items-center justify-between">
                        <div className="flex items-center">
                            <div className="md:hidden relative">
                                <HamburgerMenu onClick={handleHamburgerClick} className="text-gray-600" />
                                {showMenuGuide && (
                                    <div className="absolute left-10 top-0">
                                        <div className="relative bg-yellow-300 border border-yellow-500 text-sm font-bold text-gray-800 p-2 rounded shadow-lg whitespace-nowrap">
                                            {t('メニューをひらいてみよう！')}
                                            <div className="absolute -left-4 top-1/2 -translate-y-1/2 w-0 h-0 border-y-8 border-y-transparent border-r-8 border-r-yellow-300"></div>
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>
                        <div className="flex items-center space-x-2">
                            {selectedBook && viewMode === "picturebook" && (
                                <button
                                    onClick={handlePrintButtonClick}
                                    className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded transition duration-200 text-sm"
                                >
                                    {t('いんさつする')}
                                </button>
                            )}
                            {isAdmin && (
                                <button
                                    onClick={() => {
                                        setAdminViewMode('admin');
                                    }}
                                    className="bg-purple-500 hover:bg-purple-700 text-white font-bold py-2 px-4 rounded text-sm"
                                >
                                    {t('管理')}
                                </button>
                            )}
                        </div>
                    </div>

                    {/* Content area */}
                    <div className={`flex-1 ${viewMode === 'picturebook' ? 'overflow-hidden md:overflow-y-auto' : 'overflow-y-auto'}`}>
                        {viewMode === "new" && (
                            <NewBookForm />
                        )}
                        {viewMode === "picturebook" && (
                            <MainWindow 
                                onImageClick={(pageKey) => {
                                    setSelectedPageKey(pageKey);
                                    setIsCarouselVisible(true);
                                }}
                                setIsLoading={setIsLoading}
                            />
                        )}
                        {viewMode === "imageonly" && (
                            <ImageOnlyView
                                imageKey={imageKey}
                                onImageClick={() => setIsCarouselVisible(true)}
                            />
                        )}
                        {viewMode === "chat" && (
                            <ChatWindow />
                        )}
                    </div>

                    {/* Carousel */}
                    <Carousel
                        onImageSelected={isCarouselVisible ? (selectedImageKey) => {
                            if (selectedImageKey) {
                                if (viewMode === 'imageonly') {
                                    // 単一画像モードの場合
                                    setImageKey(selectedImageKey);
                                } else if (viewMode === 'picturebook' && selectedPageKey) {
                                    // 絵本モードの場合はページを更新
                                    handlePageImageUpdate(selectedPageKey, selectedImageKey);
                                }
                            }
                            setIsCarouselVisible(false);
                            setSelectedPageKey(null);
                        } : undefined}
                    />

                    {/* Footer area - hidden on mobile for picturebook mode */}
                    <div className={`flex flex-col ${viewMode === 'picturebook' ? 'hidden md:flex' : 'flex'}`}>
                        {/* PageController - only shows in picturebook mode on desktop */}
                        <PageController />
                        
                        {/* InlinePromptInput - hidden on mobile for picturebook mode */}
                        <InlinePromptInput 
                            onImageGeneration={viewMode === 'imageonly' ? 
                                async (pageKey, prompt) => {
                                    // 単一画像生成の場合はpageKeyを無視してhandleImageGenerationにnullを渡す
                                    await handleImageGeneration(null, prompt);
                                } : 
                                handleImageGeneration
                            }
                            onChatGeneration={handleChatGeneration}
                            forceShow={viewMode === 'imageonly'}
                        />
                    </div>
                </div>
            </>)}



            {/* Print Selection Modal */}
            {selectedBook && (
                <PrintSelectionModal
                    isOpen={isPrintModalOpen}
                    onClose={() => setIsPrintModalOpen(false)}
                    onSelectPrint={executePrint}
                    bookKey={selectedBook.key}
                />
            )}
            
            {/* Update Name Modal */}
            <UpdateNameModal
                visible={isUpdateNameModalOpen}
                onClose={() => setIsUpdateNameModalOpen(false)}
            />
        </div>
    )
}
