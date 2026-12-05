import React, { useState, useRef, useEffect } from 'react';
import service from '../services/pictureBookService';
import { pictureBooksActions, pictureBooksSelectors } from '../states/pictureBooksState';
import { viewStateSelectors, viewStateActions } from '../states/viewState';
import { useT } from '../i18n';

interface InlinePromptInputProps {
    onImageGeneration?: (pageKey: number, prompt: string) => Promise<void>;
    onChatGeneration?: (prompt: string) => Promise<void>;
    forceShow?: boolean; // 強制的に表示するためのフラグ
}

export const InlinePromptInput = (props: InlinePromptInputProps) => {
    const { onImageGeneration, onChatGeneration, forceShow } = props;
    const setIsLoading = viewStateActions.useSetLoading();
    const [prompt, setPrompt] = useState('');
    const inputRef = useRef<HTMLTextAreaElement>(null);
    const containerRef = useRef<HTMLDivElement>(null);
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    
    // Get current context
    const viewMode = viewStateSelectors.useViewMode();
    const selectedBook = pictureBooksSelectors.useSelectedPictureBook();
    const currentPageIndex = viewStateSelectors.useCurrentPageIndex();
    const t = useT();
    
    // Determine the input mode based on view mode and props
    const inputMode = viewMode === 'chat' ? 'chat' : (onImageGeneration ? 'image' : 'image');
    
    // Show on chat view or imageonly view when forced, but hide for picturebook mode
    const shouldShow = forceShow || viewMode === 'chat' || viewMode === 'imageonly';
    
    // Get current page data based on current page index (only for image mode)
    const currentPage = selectedBook?.pages[currentPageIndex];
    const currentPageKey = currentPage?.key;



    const handlePromptChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        setPrompt(e.target.value);
    };

    const handleSubmit = async () => {
        if (!prompt.trim()) {
            return;
        }

        if (inputMode === 'chat') {
            // Handle chat generation
            if (onChatGeneration) {
                await onChatGeneration(prompt.trim());
                setPrompt(''); // Clear the input after successful submission
            }
        } else {
            // Handle image generation
            if (onImageGeneration) {
                // カスタムハンドラーが提供されている場合（newimageformなど）
                await onImageGeneration(currentPageKey || 0, prompt.trim());
                setPrompt(''); // Clear the input after successful submission
            } else if (currentPageKey) {
                // 絵本のページ用のデフォルト実装
                setIsLoading(true);
                try {
                    await service.updatePage(currentPageKey, { prompt: prompt.trim() });
                    await service.createImage(currentPageKey, { prompt: prompt.trim() });
                    await refreshPictureBooks();
                    setPrompt(''); // Clear the input after successful submission
                } catch (error) {
                    console.error('Image generation error:', error);
                    alert(t('画像の生成中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
                } finally {
                    setIsLoading(false);
                }
            }
        }
    };

    const handleKeyPress = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            handleSubmit();
        }
    };

    if (!shouldShow) {
        return null;
    }

    // Get placeholder text based on mode
    const getPlaceholderText = () => {
        return inputMode === 'chat' ? t('おはなし　してみよう') : t('どんな　えを　つくる？');
    };

    return (
        <div 
            ref={containerRef}
            className="bg-white border-t shadow-lg"
        >
            <div className="flex items-start p-3 space-x-3">
                <textarea
                    ref={inputRef}
                    value={prompt}
                    onChange={handlePromptChange}
                    onKeyDown={handleKeyPress}
                    placeholder={getPlaceholderText()}
                    className="flex-1 px-4 py-3 border rounded-lg text-lg focus:outline-none focus:ring-0 focus:border-blue-500 resize-none no-touch-callout"
                    rows={1}
                    style={{ minHeight: '40px', maxHeight: '120px' }}
                    onInput={(e) => {
                        const target = e.target as HTMLTextAreaElement;
                        target.style.height = 'auto';
                        target.style.height = Math.min(target.scrollHeight, 120) + 'px';
                    }}
                />
                <button
                    onClick={handleSubmit}
                    disabled={!prompt.trim() || (inputMode === 'image' && !onImageGeneration && !currentPageKey)}
                    className={`w-12 h-12 rounded-full flex items-center justify-center transition-colors ${
                        prompt.trim() && (inputMode === 'chat' || onImageGeneration || currentPageKey)
                            ? 'bg-blue-500 hover:bg-blue-600 text-white' 
                            : 'bg-gray-300 text-gray-500 cursor-not-allowed'
                    }`}
                >
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
                    </svg>
                </button>
            </div>
        </div>
    );
};
