import React, { useState, useRef, useEffect } from 'react';
import service from '../services/pictureBookService';
import { pictureBooksActions } from '../states/pictureBooksState';
import { useT } from '../i18n';

interface StoryEditModalProps {
    visible: boolean;
    onClose: () => void;
    pageKey: number | null;
    currentStory: string;
    setIsLoading: (isLoading: boolean) => void;
}

export const StoryEditModal = (props: StoryEditModalProps) => {
    const { visible, onClose, pageKey, currentStory, setIsLoading } = props;
    const [story, setStory] = useState('');
    const [showAIEditor, setShowAIEditor] = useState(false);
    const [aiInstruction, setAIInstruction] = useState('');
    const [aiScope, setAIScope] = useState<'page' | 'all'>('page');
    const [isAIRewriting, setIsAIRewriting] = useState(false);
    const [aiMessage, setAIMessage] = useState('');
    const MAX_LENGTH = 180;
    const storyRef = useRef<HTMLTextAreaElement>(null);
    const aiInstructionRef = useRef<HTMLTextAreaElement>(null);
    const modalSessionRef = useRef<{ visible: boolean; pageKey: number | null }>({
        visible: false,
        pageKey: null,
    });
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const t = useT();

    useEffect(() => {
        const shouldInitialize = visible && (
            !modalSessionRef.current.visible || modalSessionRef.current.pageKey !== pageKey
        );
        if (shouldInitialize) {
            setStory(currentStory || '');
            setShowAIEditor(false);
            setAIInstruction('');
            setAIScope('page');
            setAIMessage('');
            // Focus on story input
            setTimeout(() => {
                storyRef.current?.focus();
            }, 100);
        }
        modalSessionRef.current = { visible, pageKey };
    }, [visible, pageKey, currentStory]);

    const handleStoryChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        setStory(e.target.value);
    };

    const getCounterColor = () => {
        const remaining = MAX_LENGTH - story.length;
        if (remaining <= 0) {
            return 'text-red-500';
        }
        if (remaining <= MAX_LENGTH * 0.2) {
            return 'text-orange-500';
        }
        return 'text-gray-500';
    };

    const handleSaveStory = async () => {
        if (!pageKey) {
            return;
        }

        setIsLoading(true);
        try {
            await service.updatePage(pageKey, { story: story });
            await refreshPictureBooks();
            handleCancel();
        } catch (error) {
            console.error('Story update error:', error);
            alert(t('おはなしの更新中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
        } finally {
            setIsLoading(false);
        }
    };

    const handleToggleAIEditor = () => {
        setShowAIEditor((current) => {
            const next = !current;
            if (next) {
                setTimeout(() => aiInstructionRef.current?.focus(), 100);
            }
            return next;
        });
        setAIMessage('');
    };

    const handleAIRewrite = async () => {
        if (!pageKey || !aiInstruction.trim()) {
            return;
        }

        setIsAIRewriting(true);
        setAIMessage('');
        try {
            const updatedBook = await service.rewriteStory(
                pageKey,
                aiInstruction.trim(),
                aiScope
            );
            const updatedPage = updatedBook.pages.find((page) => page.key === pageKey);
            if (updatedPage) {
                setStory(updatedPage.story);
            }
            await refreshPictureBooks();
            setAIMessage(t('AIで おはなしを かえました'));
        } catch (error) {
            console.error('AI story rewrite error:', error);
            alert(t('AIでおはなしをかえる途中にエラーが発生しました: ') + (error instanceof Error ? error.message : t('不明なエラー')));
        } finally {
            setIsAIRewriting(false);
        }
    };

    const handleCancel = () => {
        setStory('');
        setShowAIEditor(false);
        setAIInstruction('');
        setAIMessage('');
        onClose();
    };

    if (!visible) {
        return null;
    }

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-2 sm:p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl h-[calc(100svh-1rem)] sm:h-[82svh] sm:max-h-[760px] transform transition-all flex flex-col overflow-hidden">
                {/* Header */}
                <div className="bg-gray-50 px-3 py-3 sm:px-6 sm:py-4 rounded-t-xl border-b flex items-center gap-2">
                    <h3 className="text-base sm:text-xl font-bold text-gray-800 flex-1 min-w-0">{t('おはなしを　かえる')}</h3>
                    <button
                        type="button"
                        onClick={handleToggleAIEditor}
                        aria-expanded={showAIEditor}
                        className={`flex-none rounded-lg shadow-sm transition duration-200 min-h-[44px] px-2.5 sm:px-4 text-sm sm:text-base font-bold flex items-center justify-center ${showAIEditor ? 'bg-yellow-500 ring-2 ring-yellow-200' : 'bg-yellow-400 hover:bg-yellow-500'}`}
                    >
                        <img src="/static/images/character_social_robot.svg" alt="" className="w-5 h-5 mr-1" />
                        {t('AIで かえる')}
                    </button>
                    <button
                        type="button"
                        onClick={handleCancel}
                        aria-label={t('とじる')}
                        className="flex-none min-h-[44px] min-w-[44px] bg-gray-200 hover:bg-gray-300 rounded-full p-2 transition duration-200 focus:outline-none flex items-center justify-center"
                    >
                        <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                
                {/* Content */}
                <div className="p-3 sm:p-6 flex-1 min-h-0 overflow-y-auto flex flex-col gap-3">
                    {showAIEditor ? (
                        <section className="flex-none rounded-xl border border-yellow-300 bg-yellow-50 p-3 sm:p-4 shadow-sm">
                            <label htmlFor="ai-story-instruction" className="block text-base sm:text-lg font-bold text-gray-800 mb-2">
                                {t('どんな おはなしに かえる？')}
                            </label>
                            <textarea
                                id="ai-story-instruction"
                                ref={aiInstructionRef}
                                value={aiInstruction}
                                maxLength={500}
                                onChange={(event) => {
                                    setAIInstruction(event.target.value);
                                    setAIMessage('');
                                }}
                                placeholder={t('たとえば、うちゅうを ぼうけんする おはなしにして')}
                                className="w-full min-h-[76px] border border-yellow-300 rounded-lg py-2 px-3 text-black font-bold text-base sm:text-lg resize-none focus:outline-none focus:ring-2 focus:ring-yellow-400"
                            />
                            <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end">
                                <fieldset className="flex-1 min-w-0">
                                    <legend className="text-sm font-bold text-gray-600 mb-1">{t('かえる はんい')}</legend>
                                    <div className="grid grid-cols-2 gap-2" role="group">
                                        <button
                                            type="button"
                                            aria-pressed={aiScope === 'page'}
                                            onClick={() => setAIScope('page')}
                                            className={`min-h-[44px] rounded-lg border-2 px-2 py-2 text-sm sm:text-base font-bold transition ${aiScope === 'page' ? 'border-blue-500 bg-blue-500 text-white' : 'border-gray-300 bg-white text-gray-700 hover:border-blue-300'}`}
                                        >
                                            {t('この ページ だけ')}
                                        </button>
                                        <button
                                            type="button"
                                            aria-pressed={aiScope === 'all'}
                                            onClick={() => setAIScope('all')}
                                            className={`min-h-[44px] rounded-lg border-2 px-2 py-2 text-sm sm:text-base font-bold transition ${aiScope === 'all' ? 'border-blue-500 bg-blue-500 text-white' : 'border-gray-300 bg-white text-gray-700 hover:border-blue-300'}`}
                                        >
                                            {t('ぜんぶの ページ')}
                                        </button>
                                    </div>
                                </fieldset>
                                <button
                                    type="button"
                                    onClick={handleAIRewrite}
                                    disabled={!aiInstruction.trim() || isAIRewriting}
                                    className="w-full sm:w-40 min-h-[44px] bg-yellow-400 hover:bg-yellow-500 disabled:bg-gray-300 disabled:cursor-not-allowed rounded-lg shadow-md transition duration-200 px-3 py-2 text-base font-bold flex items-center justify-center"
                                >
                                    <img src="/static/images/character_social_robot.svg" alt="" className="w-5 h-5 mr-1" />
                                    {isAIRewriting ? t('かんがえ中') : t('AIで かえる')}
                                </button>
                            </div>
                            {aiMessage ? (
                                <p className="mt-2 text-sm font-bold text-green-700" role="status">{aiMessage}</p>
                            ) : null}
                        </section>
                    ) : null}
                    <div className="relative flex-1 min-h-[140px]">
                        <textarea
                            ref={storyRef}
                            className="w-full h-full border rounded py-3 px-4 pb-8 text-black font-bold text-base sm:text-lg resize-none no-touch-callout"
                            value={story}
                            onChange={handleStoryChange}
                            placeholder={t('おはなしを　かいて　ください')}
                        />
                        <div className={`absolute bottom-2 right-2 text-sm ${getCounterColor()}`}>{`${story.length}/${MAX_LENGTH}`}</div>
                    </div>
                </div>
                
                {/* Footer */}
                <div className="bg-gray-50 px-3 py-3 sm:px-6 sm:py-4 rounded-b-xl border-t flex-shrink-0 flex gap-2">
                    <button
                        onClick={handleSaveStory}
                        disabled={isAIRewriting}
                        className="flex-1 bg-orange-500 hover:bg-orange-700 disabled:bg-gray-300 text-white font-bold py-3 px-4 rounded-lg transition duration-200"
                    >
                          {t('かえる')}
                    </button>
                    <button
                        onClick={handleCancel}
                        disabled={isAIRewriting}
                        className="flex-1 bg-blue-500 hover:bg-blue-700 disabled:bg-gray-300 text-white font-bold py-3 px-4 rounded-lg transition duration-200"
                    >
                          {t('やめる')}
                    </button>
                </div>
            </div>
        </div>
    );
};
