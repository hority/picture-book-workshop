import React, { useState, useRef, useEffect, useMemo } from 'react';
import party from 'party-js';
import service from '../services/pictureBookService';
import { imageStyleService, ImageStyle } from '../services/imageStyleService';
import { pictureBooksSelectors } from '../states/pictureBooksState';
import { Carousel } from './carousel';
import { StyleSelectionModal } from './styleSelectionModal';
import { useT } from '../i18n';

const STYLE_KEY = 'imageCreationStyle';
const PROMPT_KEY_PREFIX = 'imageCreationPrompt';

interface ImageCreationModalProps {
    visible: boolean;
    onClose: () => void;
    pageKey: number | null;
    defaultImage?: string | null;
    editingImageKey?: string | null;
    onImageCreated?: (imageKey: string) => void;
    setIsLoading: (isLoading: boolean) => void;
}

export const ImageCreationModal = (props: ImageCreationModalProps) => {
    const { visible, onClose, pageKey, defaultImage, editingImageKey, onImageCreated, setIsLoading } = props;
    const [prompt, setPrompt] = useState('');
    const [imagePreview, setImagePreview] = useState<string | null>(null);
    const [isLoadingHint, setIsLoadingHint] = useState(false);
    const [isLoadingImage, setIsLoadingImage] = useState(false);
    const [useImage, setUseImage] = useState(false);
    const [highFidelity, setHighFidelity] = useState(false);
    const [style, setStyle] = useState('なし');
    const [currentImageKey, setCurrentImageKey] = useState<string | null>(null);
    const [showStyleSelect, setShowStyleSelect] = useState(false);
    const [showCarousel, setShowCarousel] = useState(false);
    const [availableStyles, setAvailableStyles] = useState<ImageStyle[]>([]);
    const promptRef = useRef<HTMLTextAreaElement>(null);
    const imageRef = useRef<HTMLImageElement>(null);
    const [shouldCelebrate, setShouldCelebrate] = useState(false);
    const [showPromptClearConfirm, setShowPromptClearConfirm] = useState(false);
    const [showImageClearConfirm, setShowImageClearConfirm] = useState(false);
    const [isImageFullscreen, setIsImageFullscreen] = useState(false);
    const selectedBook = pictureBooksSelectors.useSelectedPictureBook();
    const t = useT();

    const promptStorageKey = useMemo(() => {
        return selectedBook && pageKey ? `${PROMPT_KEY_PREFIX}-${selectedBook.key}-${pageKey}` : null;
    }, [selectedBook, pageKey]);

    const updatePrompt = (value: string) => {
        setPrompt(value);
        if (promptStorageKey) {
            localStorage.setItem(promptStorageKey, value);
        }
    };

    useEffect(() => {
        if (visible) {
            const storedPrompt = promptStorageKey ? localStorage.getItem(promptStorageKey) || '' : '';
            setPrompt(storedPrompt);

            const initialImage = defaultImage || null;
            setImagePreview(initialImage);

            const storedStyle = localStorage.getItem(STYLE_KEY) || 'なし';
            setStyle(storedStyle);

            const hasImage = editingImageKey ? true : false;
            const imageKey = editingImageKey || null;
            setCurrentImageKey(imageKey);
            setUseImage(hasImage);
            setHighFidelity(hasImage);

            // Load available styles
            loadStyles();

            // Focus on prompt input
            setTimeout(() => {
                promptRef.current?.focus();
            }, 100);
        } else {
            setIsImageFullscreen(false);
        }
    }, [visible, defaultImage, editingImageKey, promptStorageKey]);

    const loadStyles = async () => {
        try {
            const styles = await imageStyleService.getActiveStyles();
            setAvailableStyles(styles);
        } catch (error) {
            console.error('Failed to load styles:', error);
        }
    };

    const handlePromptChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        updatePrompt(e.target.value);
    };

    const handleImageLoad = () => {
        if (shouldCelebrate && imageRef.current) {
            party.sparkles(imageRef.current, {
                shapes: ['star'],
                count: party.variation.range(20, 40),
            });
            setShouldCelebrate(false);
        }
    };



    const handleStyleSelect = (s: string) => {
        setStyle(s);
        localStorage.setItem(STYLE_KEY, s);
    };

    const handleHintRequest = async () => {
        if (!pageKey) {
            return;
        }

        setIsLoadingHint(true);
        try {
            const result = await service.generatePromptHint(pageKey);
            updatePrompt(result.prompt);
            // Focus on textarea after setting prompt
            setTimeout(() => {
                promptRef.current?.focus();
            }, 100);
        } catch (error) {
            console.error('Hint generation error:', error);
            alert(t('ヒントの生成中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
        } finally {
            setIsLoadingHint(false);
        }
    };

    const handleCreateImage = async () => {
        if (!prompt.trim()) {
            return;
        }

        const basePrompt = prompt.trim();
        let finalPrompt = basePrompt;
        
        // Find the selected style and add its prompt addition
        const selectedStyle = availableStyles.find(s => s.name === style);
        if (selectedStyle && selectedStyle.prompt_addition) {
            finalPrompt = `${finalPrompt}, ${selectedStyle.prompt_addition}`;
        }

        setIsLoadingImage(true);
        setIsLoading(true);
        try {
            if (currentImageKey && useImage) {
                const body = {
                    prompt: finalPrompt,
                    left: 0,
                    top: 0,
                    width: 0,
                    height: 0,
                    ...(highFidelity ? { input_fidelity: 'high' } : {}),
                };
                const result = await service.editImage(currentImageKey, body);
                if (pageKey) {
                    await service.updatePage(pageKey, { image_url: result.key, prompt: finalPrompt });
                }
                setImagePreview(`./api/image/${result.key}.png`);
                setCurrentImageKey(result.key);
                setShouldCelebrate(true);
            } else if (pageKey) {
                await service.updatePage(pageKey, { prompt: finalPrompt });
                const result = await service.createImage(pageKey, { prompt: finalPrompt, use_image: false });
                const key = (result as any).key || (result as any).image_url;
                if (key) {
                    setImagePreview(`./api/image/${key}.png`);
                    setCurrentImageKey(key);
                    setUseImage(true);
                    setHighFidelity(true);
                    setShouldCelebrate(true);
                }
            }

            if (onImageCreated) {
                onImageCreated('refresh');
            }
        } catch (error) {
            console.error('Image creation error:', error);
            alert(t('画像の作成中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
        } finally {
            setIsLoadingImage(false);
            setIsLoading(false);
        }
    };

    const handleImageSelected = async (imageKey: string | null) => {
        setShowCarousel(false);
        if (!imageKey || !pageKey) {
            return;
        }
        setIsLoading(true);
        try {
            await service.updatePage(pageKey, { image_url: imageKey });
            setImagePreview(`./api/image/${imageKey}.png`);
            setCurrentImageKey(imageKey);
            setUseImage(true);
            setHighFidelity(true);
            setShouldCelebrate(true);
            if (onImageCreated) {
                onImageCreated('refresh');
            }
        } finally {
            setIsLoading(false);
        }
    };

    const handleClearImage = () => {
        if (!pageKey || !imagePreview) {
            return;
        }
        setShowImageClearConfirm(true);
    };

    const confirmClearImage = async () => {
        if (!pageKey) return;
        setIsLoading(true);
        try {
            await service.updatePage(pageKey, { image_url: '' });
            setImagePreview(null);
            setCurrentImageKey(null);
            setUseImage(false);
            setHighFidelity(false);
            if (onImageCreated) {
                onImageCreated('refresh');
            }
        } finally {
            setIsLoading(false);
        }
        setShowImageClearConfirm(false);
    };

    const cancelClearImage = () => {
        setShowImageClearConfirm(false);
    };

    const handleImageClick = () => {
        if (imagePreview) {
            promptRef.current?.blur();
            setIsImageFullscreen(true);
        }
    };

    const handlePromptClear = () => {
        if (!prompt) {
            return;
        }
        setShowPromptClearConfirm(true);
    };

    const confirmPromptClear = () => {
        updatePrompt('');
        if (promptStorageKey) {
            localStorage.removeItem(promptStorageKey);
        }
        setShowPromptClearConfirm(false);
        setTimeout(() => {
            promptRef.current?.focus();
        }, 100);
    };

    const handleCancel = () => {
        setPrompt('');
        setImagePreview(null);
        onClose();
    };
    if (!visible) {
        return null;
    }

    return (
        <>
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-md h-[calc(55svh+4rem)] flex flex-col overflow-hidden transform translate-y-[100px] md:translate-y-[70px]">
                <div className="bg-gray-50 px-4 py-3 rounded-t-xl border-b flex justify-between items-center">
                    <h3 className="text-lg font-bold text-gray-800">{t('えを つくる')}</h3>
                    <button
                        onClick={handleCancel}
                        className="bg-gray-200 hover:bg-gray-300 rounded-full p-2 transition duration-200 focus:outline-none"
                    >
                        <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                {/* Upper half */}
                <div className="flex h-[calc(25svh+0.5rem)] px-2 pt-2 pb-1 flex-none">
                    <div className="w-[25svh] mb-2">
                        <div className="w-full aspect-square border rounded-lg overflow-hidden bg-gray-100">
                            {imagePreview && (
                                <img
                                    ref={imageRef}
                                    src={imagePreview}
                                    alt="Current"
                                    className="w-full h-full object-cover cursor-pointer aspect-square"
                                    onClick={handleImageClick}
                                    onLoad={handleImageLoad}
                                />
                            )}
                        </div>
                    </div>
                    <div className="flex flex-col ml-2 flex-1 justify-between">
                        <div className="flex space-x-2">
                            <button
                                onClick={() => setShowCarousel(true)}
                                className="bg-blue-500 hover:bg-blue-600 text-white rounded-lg shadow-md transition duration-200 w-32 h-12 text-lg"
                            >
                                {t('えを えらぶ')}
                            </button>
                            {imagePreview && (
                                <button
                                    onClick={handleClearImage}
                                    className="w-12 h-12 bg-red-500 hover:bg-red-600 text-white rounded-lg shadow-md flex items-center justify-center"
                                    title="絵をクリア"
                                >
                                    <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 6h18M8 6v12m8-12v12M5 6l1 14a2 2 0 002 2h8a2 2 0 002-2l1-14M10 6V4h4v2" />
                                    </svg>
                                </button>
                            )}
                        </div>
                        <div className="flex justify-end mt-1">
                            <button
                                onClick={handleHintRequest}
                                disabled={!pageKey || isLoadingHint || isLoadingImage}
                                className="bg-yellow-400 hover:bg-yellow-500 disabled:bg-gray-300 disabled:cursor-not-allowed rounded-lg shadow-md transition duration-200 w-32 h-10 text-lg flex items-center justify-center"
                            >
                                <img src="/static/images/character_social_robot.svg" alt="" className="w-5 h-5 mr-1" />
                                {isLoadingHint ? t('かんがえ中') : t('ヒント')}
                            </button>
                        </div>
                    </div>
                </div>
                {/* Lower half */}
                <div className="flex flex-col flex-1 p-2">
                    <div className="relative flex-1">
                        <textarea
                            ref={promptRef}
                            autoFocus
                            className="w-full h-full border border-gray-300 rounded p-1 pr-8 text-black font-bold text-lg resize-none focus:outline-none no-touch-callout"
                            value={prompt}
                            onChange={handlePromptChange}
                            placeholder={t('どんな　えを　つくる？')}
                        />
                        <button
                            onClick={handlePromptClear}
                            className="absolute top-2 right-2 text-gray-500 hover:text-gray-700"
                        >
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 6h18M8 6v12m8-12v12M5 6l1 14a2 2 0 002 2h8a2 2 0 002-2l1-14M10 6V4h4v2" />
                            </svg>
                        </button>
                    </div>
                    <div className="flex space-x-2 mt-2">
                        <button
                            type="button"
                            onClick={() => setShowStyleSelect(true)}
                            className={`${style === 'なし' ? 'bg-gray-300 text-gray-700' : 'bg-green-500 text-white'} hover:opacity-90 rounded-lg h-10 px-2 text-[0.65rem] shadow-md transition duration-200 flex flex-col items-center justify-center w-16`}
                        >
                            <span className="font-bold leading-none">{t('スタイル')}</span>
                            <span className="font-bold leading-none">{t(style)}</span>
                        </button>
                        <button
                            onClick={handleCreateImage}
                            disabled={!prompt.trim() || isLoadingImage}
                            className="flex-1 bg-orange-500 hover:bg-orange-600 disabled:bg-gray-400 disabled:cursor-not-allowed text-white font-bold h-10 px-2 whitespace-nowrap rounded-lg transition-all duration-200 flex items-center justify-center"
                        >
                            {isLoadingImage ? (
                                <>
                                    <svg className="animate-spin h-5 w-5" fill="none" viewBox="0 0 24 24">
                                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                                    </svg>
                                    <span className="ml-1">{t('作成中...')}</span>
                                </>
                            ) : (
                                <span>{t('えを つくる')}</span>
                            )}
                        </button>
                        <button
                            onClick={handleCancel}
                            disabled={isLoadingImage}
                            className="bg-gray-500 hover:bg-gray-600 disabled:bg-gray-400 disabled:cursor-not-allowed text-white font-bold h-10 px-2 rounded-lg transition-all duration-200 w-16"
                        >
                            {t('とじる')}
                        </button>
                    </div>
                </div>
            </div>
        </div>
        <Carousel onImageSelected={showCarousel ? handleImageSelected : undefined} />
        <StyleSelectionModal
            visible={showStyleSelect}
            onClose={() => setShowStyleSelect(false)}
            currentStyle={style}
            onStyleSelected={handleStyleSelect}
            availableStyles={availableStyles}
        />
        {isImageFullscreen && imagePreview && (
            <div
                className="fixed inset-0 bg-black flex items-center justify-center z-50"
                onClick={() => setIsImageFullscreen(false)}
            >
                <div className="flex flex-col items-center">
                    <img src={imagePreview} alt="Full" className="max-w-full max-h-full" />
                    <div className="text-white opacity-70 text-sm mt-2 select-none">
                        {t('タップして　とじます')}
                    </div>
                </div>
            </div>
        )}
        {showPromptClearConfirm && (
            <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
                <div className="bg-white rounded-lg p-4 w-64">
                    <p className="mb-4 font-bold text-center">{t('えの　せつめいぶんを　けしますか？')}</p>
                    <div className="flex justify-center space-x-4">
                        <button
                            onClick={() => setShowPromptClearConfirm(false)}
                            className="bg-gray-300 hover:bg-gray-400 rounded-lg px-4 py-2"
                        >
                            {t('いいえ')}
                        </button>
                        <button
                            onClick={confirmPromptClear}
                            className="bg-red-500 hover:bg-red-600 text-white rounded-lg px-4 py-2"
                        >
                            {t('はい')}
                        </button>
                    </div>
                </div>
            </div>
        )}
        {showImageClearConfirm && (
            <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
                <div className="bg-white rounded-lg p-4 w-64">
                    <p className="mb-4 font-bold text-center">{t('このえを　けしても　いい？')}</p>
                    <div className="flex justify-center space-x-4">
                        <button
                            onClick={cancelClearImage}
                            className="bg-gray-300 hover:bg-gray-400 rounded-lg px-4 py-2"
                        >
                            {t('いいえ')}
                        </button>
                        <button
                            onClick={confirmClearImage}
                            className="bg-red-500 hover:bg-red-600 text-white rounded-lg px-4 py-2"
                        >
                            {t('はい')}
                        </button>
                    </div>
                </div>
            </div>
        )}
        </>
    );
};