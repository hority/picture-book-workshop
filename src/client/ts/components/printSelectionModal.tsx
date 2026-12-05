import React, { useState, useEffect } from 'react';
import service from '../services/pictureBookService';
import { openPreview } from '../preview';
import { Page } from '../preview/types';
import { useT } from '../i18n';
import { languageSelectors } from '../states/languageState';

interface PrintSelectionModalProps {
    isOpen: boolean;
    onClose: () => void;
    onSelectPrint: (orientation: 'portrait' | 'landscape', color: string) => void;
    bookKey: number;
}

export const PrintSelectionModal = ({ isOpen, onClose, onSelectPrint, bookKey }: PrintSelectionModalProps) => {
    const colors = ['#ffffff', '#f87171', '#fb923c', '#facc15', '#4ade80', '#60a5fa', '#a78bfa', '#f472b6'];
    const [selectedColor, setSelectedColor] = useState<string>(colors[0]);
    const [videoGenerating, setVideoGenerating] = useState(false);
    const [videoMessage, setVideoMessage] = useState<string | undefined>(undefined);
    const [videoUrl, setVideoUrl] = useState<string | undefined>(undefined);
    const [shareLinks, setShareLinks] = useState<{ bookKey: number; portrait: string; landscape: string } | null>(null);
    const [shareError, setShareError] = useState(false);
    const t = useT();
    const lang = languageSelectors.useLanguage();

    const translateVideoMessage = (jp: string): string => {
        if (lang === 'ja') return jp;
        const pageMatch = jp.match(/(\d+)ページ目を生成しています/);
        if (pageMatch) {
            return `Generating page ${pageMatch[1]}`;
        }
        return t(jp);
    };

    useEffect(() => {
        setVideoGenerating(false);
        setVideoMessage(undefined);
        setVideoUrl(undefined);
    }, [bookKey]);

    useEffect(() => {
        setShareLinks(null);
        setShareError(false);
        if (!isOpen) return;
        const controller = new AbortController();
        fetch(`./api/picturebook/${bookKey}/share`, {
            credentials: 'same-origin',
            cache: 'no-store',
            signal: controller.signal,
        })
            .then(response => {
                if (!response.ok) throw new Error('Could not create PDF share links');
                return response.json();
            })
            .then(data => {
                if (typeof data.portrait !== 'string' || typeof data.landscape !== 'string') {
                    throw new Error('Invalid PDF share links');
                }
                // Keep bearer links on our origin, even if a proxy is misconfigured.
                for (const value of [data.portrait, data.landscape]) {
                    const url = new URL(value, window.location.origin);
                    if (url.origin !== window.location.origin || !url.searchParams.get('token')) {
                        throw new Error('Invalid PDF share link origin or token');
                    }
                }
                if (!controller.signal.aborted) {
                    setShareLinks({ bookKey, portrait: data.portrait, landscape: data.landscape });
                }
            })
            .catch(() => {
                if (!controller.signal.aborted) setShareError(true);
            });
        return () => controller.abort();
    }, [isOpen, bookKey]);

    if (!isOpen) return null;

    const handlePortraitPDFSelect = () => {
        onSelectPrint('portrait', selectedColor);
        onClose();
    };

    const handleLandscapePDFSelect = () => {
        onSelectPrint('landscape', selectedColor);
        onClose();
    };

    const handlePortraitQRSelect = () => {
        openShareQR('portrait');
    };

    const handleLandscapeQRSelect = () => {
        openShareQR('landscape');
    };

    const openBookPreview = async (mode: 'vertical' | 'horizontal') => {
        try {
            const book = await service.get(bookKey);
            const pages: Page[] = book.pages.map((p: any) => ({
                id: p.key,
                imageUrl: p.image_url,
                text: p.story,
            }));
            if (pages.length > 0) {
                if (book.title) {
                    pages[0].text = book.title;
                }
                if (book.user?.name) {
                    pages[0].author = book.user.name;
                }
            }
            openPreview(pages, lang, mode);
        } catch (e) {
            console.error('failed to open preview', e);
        }
    };

    const handlePreview = async () => {
        await openBookPreview('vertical');
    };

    const handleHorizontalPreview = async () => {
        await openBookPreview('horizontal');
    };

    const handleVideoClick = async () => {
        if (videoUrl) {
            window.open(videoUrl, '_blank');
            return;
        }
        if (videoGenerating) return;

        try {
            const book = await service.get(bookKey);
            if (!book.is_complete) {
                  setVideoMessage(t('えほんを　かんせい　させると　どうがで　みられるよ'));
                return;
            }
        } catch (e) {
            console.error('failed to check book status', e);
              setVideoMessage(t('えほんの　じょうたい　を　かくにん　できませんでした'));
            return;
        }

        setVideoGenerating(true);
        setVideoMessage(translateVideoMessage('じゅんびしています'));
        try {
            const start = await service.startVideoJob(bookKey);
            if (start.status === 'finished' && start.player_url) {
                setVideoUrl(start.player_url);
                setVideoMessage(translateVideoMessage('かんせいしました'));
            } else {
                const jobId = start.job_id;
                let finished = false;
                while (!finished) {
                    await new Promise((r) => setTimeout(r, 2000));
                    const job = await service.getVideoJob(jobId);
                    if (job.message) {
                        setVideoMessage(translateVideoMessage(job.message));
                    }
                    if (job.status === 'finished') {
                        if (job.player_url) {
                            setVideoUrl(job.player_url);
                        }
                        finished = true;
                    } else if (job.status === 'error') {
                        alert(job.message || t('動画作成に失敗しました'));
                        finished = true;
                    }
                }
            }
        } catch (e) {
            console.error('video job error', e);
            alert(t('動画の生成中にエラーが発生しました'));
        } finally {
            setVideoGenerating(false);
        }
    };

    const shareReady = shareLinks?.bookKey === bookKey;
    const openShareQR = (orientation: 'portrait' | 'landscape') => {
        if (!shareReady || !shareLinks) return;
        const url = new URL(shareLinks[orientation], window.location.origin);
        url.searchParams.set('borderColor', selectedColor);
        // Never send the bearer token to a third-party QR provider.
        window.open(`/api/qrcode?size=300x300&data=${encodeURIComponent(url.toString())}`, '_blank', 'noopener,noreferrer');
    };

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-2 sm:p-4" style={{ margin: '0px' }}>
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl max-h-[90vh] h-full sm:h-auto transform transition-all flex flex-col">
                {/* Header */}
                <div className="bg-gray-50 px-4 py-2 sm:px-8 sm:py-6 rounded-t-xl border-b flex justify-between items-center">
                    <h3 className="text-lg sm:text-xl font-bold text-gray-800">{t('いんさつする')}</h3>
                    <button
                        onClick={onClose}
                        className="bg-gray-200 hover:bg-gray-300 rounded-full p-2 sm:p-3 transition duration-200 focus:outline-none"
                    >
                        <svg className="w-4 h-4 sm:w-6 sm:h-6 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                {/* Content */}
                <div className="px-3 py-3 sm:px-8 sm:py-6 flex-1 min-h-0 overflow-y-auto">
                    <div className="flex justify-center mb-4 space-x-2">
                        {colors.map((c) => (
                            <button
                                key={c}
                                onClick={() => setSelectedColor(c)}
                                className={`w-6 h-6 sm:w-8 sm:h-8 rounded-full border-2 ${selectedColor === c ? 'ring-2 ring-offset-2 ring-blue-500' : ''}`}
                                style={{ backgroundColor: c }}
                            />
                        ))}
                    </div>
                    <p className="text-sm text-center text-gray-600 mb-3" role={shareError ? 'alert' : 'status'}>
                        {shareError
                            ? t('QRコードを つくれませんでした。とじて もういちど おためしください。')
                            : shareReady
                                ? t('このQRコードは 7日間 つかえます。たいせつに ほかんしてね。')
                                : t('QRコードを つくっています…')}
                    </p>
                    <div className="grid grid-cols-2 gap-3 sm:gap-6">
                        {/* Portrait PDF */}
                        <button
                            onClick={handlePortraitPDFSelect}
                            className="group border-2 border-gray-200 hover:border-blue-500 rounded-xl p-2 sm:p-4 transition duration-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                        >
                            <div className="flex flex-col items-center space-y-1 sm:space-y-2">
                                <div className="flex items-center">
                                    <div className="bg-blue-50 group-hover:bg-blue-100 p-1 sm:p-3 rounded-lg transition duration-200">
                                        {/* Portrait SVG Icon */}
                                        <svg className="w-8 h-10 sm:w-16 sm:h-20 text-blue-600" fill="currentColor" viewBox="0 0 100 120">
                                        {/* Paper outline */}
                                        <rect x="10" y="10" width="80" height="100" fill="white" stroke="currentColor" strokeWidth="2" rx="2"/>

                                        {/* Image area (top half) */}
                                        <rect x="20" y="20" width="60" height="35" fill="#e5f3ff" stroke="currentColor" strokeWidth="1" rx="1"/>
                                        <circle cx="30" cy="32" r="3" fill="currentColor" opacity="0.3"/>
                                        <polygon points="25,45 35,35 45,40 65,25 65,50 25,50" fill="currentColor" opacity="0.3"/>
                                        
                                        {/* Text lines (bottom half) */}
                                        <line x1="20" y1="65" x2="80" y2="65" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="20" y1="72" x2="75" y2="72" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="20" y1="79" x2="80" y2="79" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="20" y1="86" x2="65" y2="86" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="20" y1="93" x2="80" y2="93" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="20" y1="100" x2="70" y2="100" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        </svg>
                                    </div>
                                </div>
                                <div className="text-center">
                                    <h4 className="text-sm sm:text-lg font-bold text-gray-800">{t('たて(PDF)')}</h4>
                                </div>
                            </div>
                        </button>

                        {/* Landscape PDF */}
                        <button
                            onClick={handleLandscapePDFSelect}
                            className="group border-2 border-gray-200 hover:border-green-500 rounded-xl p-2 sm:p-4 transition duration-200 focus:outline-none focus:ring-2 focus:ring-green-500"
                        >
                            <div className="flex flex-col items-center space-y-1 sm:space-y-2">
                                <div className="flex items-center">
                                    <div className="bg-green-50 group-hover:bg-green-100 p-1 sm:p-3 rounded-lg transition duration-200">
                                        {/* Landscape SVG Icon */}
                                        <svg className="w-10 h-8 sm:w-20 sm:h-16 text-green-600" fill="currentColor" viewBox="0 0 120 100">
                                        {/* Paper outline */}
                                        <rect x="10" y="10" width="100" height="80" fill="white" stroke="currentColor" strokeWidth="2" rx="2"/>
                                        
                                        {/* Image area (left half) */}
                                        <rect x="20" y="20" width="40" height="60" fill="#e8f5e8" stroke="currentColor" strokeWidth="1" rx="1"/>
                                        <circle cx="30" cy="32" r="3" fill="currentColor" opacity="0.3"/>
                                        <polygon points="25,65 35,45 45,55 55,35 55,75 25,75" fill="currentColor" opacity="0.3"/>
                                        
                                        {/* Text lines (right half) */}
                                        <line x1="70" y1="30" x2="95" y2="30" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="70" y1="37" x2="90" y2="37" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="70" y1="44" x2="95" y2="44" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="70" y1="51" x2="85" y2="51" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="70" y1="58" x2="95" y2="58" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="70" y1="65" x2="88" y2="65" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        <line x1="70" y1="72" x2="95" y2="72" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                        </svg>
                                    </div>
                                </div>
                                <div className="text-center">
                                    <h4 className="text-sm sm:text-lg font-bold text-gray-800">{t('よこ(PDF)')}</h4>
                                </div>
                            </div>
                        </button>

                        {/* Portrait QR */}
                        <button
                            onClick={handlePortraitQRSelect}
                            disabled={!shareReady}
                            className="group border-2 border-gray-200 hover:border-purple-500 rounded-xl p-2 sm:p-4 transition duration-200 focus:outline-none focus:ring-2 focus:ring-purple-500"
                        >
                            <div className="flex flex-col items-center space-y-1 sm:space-y-2">
                                <div className="bg-purple-50 group-hover:bg-purple-100 p-1 sm:p-3 rounded-lg transition duration-200">
                                    {/* QR Icon */}
                                    <svg className="w-8 h-8 sm:w-12 sm:h-12 text-purple-600" fill="currentColor" viewBox="0 0 100 100">
                                        <rect x="5" y="5" width="25" height="25" rx="3"/>
                                        <rect x="5" y="70" width="25" height="25" rx="3"/>
                                        <rect x="70" y="5" width="25" height="25" rx="3"/>
                                        <rect x="40" y="40" width="10" height="10"/>
                                        <rect x="55" y="40" width="10" height="10"/>
                                        <rect x="40" y="55" width="10" height="10"/>
                                        <rect x="55" y="55" width="10" height="10"/>
                                        <rect x="70" y="70" width="10" height="10"/>
                                        <rect x="85" y="70" width="10" height="10"/>
                                        <rect x="70" y="85" width="10" height="10"/>
                                        <rect x="85" y="85" width="10" height="10"/>
                                    </svg>
                                </div>
                                <div className="text-center">
                          <h4 className="text-sm sm:text-lg font-bold text-gray-800">{t('たて(QR)')}</h4>
                                </div>
                            </div>
                        </button>

                        {/* Landscape QR */}
                        <button
                            onClick={handleLandscapeQRSelect}
                            disabled={!shareReady}
                            className="group border-2 border-gray-200 hover:border-purple-500 rounded-xl p-2 sm:p-4 transition duration-200 focus:outline-none focus:ring-2 focus:ring-purple-500"
                        >
                            <div className="flex flex-col items-center space-y-1 sm:space-y-2">
                                <div className="bg-purple-50 group-hover:bg-purple-100 p-1 sm:p-3 rounded-lg transition duration-200">
                                    {/* QR Icon */}
                                    <svg className="w-8 h-8 sm:w-12 sm:h-12 text-purple-600" fill="currentColor" viewBox="0 0 100 100">
                                        <rect x="5" y="5" width="25" height="25" rx="3"/>
                                        <rect x="5" y="70" width="25" height="25" rx="3"/>
                                        <rect x="70" y="5" width="25" height="25" rx="3"/>
                                        <rect x="40" y="40" width="10" height="10"/>
                                        <rect x="55" y="40" width="10" height="10"/>
                                        <rect x="40" y="55" width="10" height="10"/>
                                        <rect x="55" y="55" width="10" height="10"/>
                                        <rect x="70" y="70" width="10" height="10"/>
                                        <rect x="85" y="70" width="10" height="10"/>
                                        <rect x="70" y="85" width="10" height="10"/>
                                        <rect x="85" y="85" width="10" height="10"/>
                                    </svg>
                                </div>
                                <div className="text-center">
                          <h4 className="text-sm sm:text-lg font-bold text-gray-800">{t('よこ(QR)')}</h4>
                                </div>
                            </div>
                        </button>

                        {/* Preview */}
                        <button
                            onClick={handlePreview}
                            className="group border-2 border-gray-200 hover:border-purple-500 rounded-xl p-2 sm:p-4 transition duration-200 focus:outline-none focus:ring-2 focus:ring-purple-500"
                        >
                            <div className="flex flex-col items-center space-y-1 sm:space-y-2">
                                <div className="bg-purple-50 group-hover:bg-purple-100 p-1 sm:p-3 rounded-lg transition duration-200">
                                    <svg className="w-8 h-8 sm:w-12 sm:h-12 text-purple-600" fill="currentColor" viewBox="0 0 24 24">
                                        <path d="M12 5c-7.633 0-11 7-11 7s3.367 7 11 7 11-7 11-7-3.367-7-11-7zm0 12a5 5 0 110-10 5 5 0 010 10zm0-8a3 3 0 100 6 3 3 0 000-6z"/>
                                    </svg>
                                </div>
                                <div className="text-center">
                                      <h4 className="text-sm sm:text-lg font-bold text-gray-800">{t('えほんをよむ')}</h4>
                                </div>
                            </div>
                        </button>


                        {/* Horizontal Preview */}
                        <button
                            onClick={handleHorizontalPreview}
                            className="group border-2 border-gray-200 hover:border-purple-500 rounded-xl p-2 sm:p-4 transition duration-200 focus:outline-none focus:ring-2 focus:ring-purple-500"
                        >
                            <div className="flex flex-col items-center space-y-1 sm:space-y-2">
                                <div className="bg-purple-50 group-hover:bg-purple-100 p-1 sm:p-3 rounded-lg transition duration-200">
                                    <svg className="w-8 h-8 sm:w-12 sm:h-12 text-purple-600" fill="currentColor" viewBox="0 0 24 24">
                                        <path d="M3 5h18v14H3zM5 7v10h8V7H5zm10 0v10h4V7h-4z"/>
                                    </svg>
                                </div>
                                <div className="text-center">
                                      <h4 className="text-sm sm:text-lg font-bold text-gray-800">{t('えほんをよむ(よこ)')}</h4>
                                </div>
                            </div>
                        </button>

                        {/* Video */}
                        <div className="col-span-2 flex flex-col items-center space-y-2">
                            <button
                                onClick={handleVideoClick}
                                disabled={videoGenerating}
                                className={`group border-2 border-gray-200 rounded-xl p-2 sm:p-4 transition duration-200 focus:outline-none focus:ring-2 focus:ring-green-500 flex flex-col items-center ${videoGenerating ? 'opacity-50 cursor-not-allowed' : 'hover:border-green-500'}`}
                            >
                                <div className="bg-green-50 group-hover:bg-green-100 p-1 sm:p-3 rounded-lg transition duration-200">
                                    <svg className="w-8 h-8 sm:w-12 sm:h-12 text-green-600" fill="currentColor" viewBox="0 0 24 24">
                                        <polygon points="6,4 20,12 6,20" />
                                    </svg>
                                </div>
                                <div className="text-center">
                                    <h4 className="text-sm sm:text-lg font-bold text-gray-800">
                                      {videoUrl ? t('どうがをみる') : t('どうがをつくる')}
                                    </h4>
                                </div>
                            </button>
                            {videoMessage && (
                                  <div className="text-sm text-gray-600 text-center">{videoMessage}</div>
                            )}
                        </div>
                    </div>
                </div>

                {/* Footer */}
                <div className="bg-gray-50 px-4 py-3 sm:px-8 sm:py-8 rounded-b-xl border-t">
                    <button
                        onClick={onClose}
                        className="w-full bg-gray-500 hover:bg-gray-700 text-white font-bold py-3 px-4 sm:py-4 sm:px-8 rounded-lg transition duration-200 text-base sm:text-lg"
                    >
                          {t('やめる')}
                    </button>
                </div>
            </div>
        </div>
    );
};

