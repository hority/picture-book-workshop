import React, { useState, useRef, useEffect } from 'react';
import service from '../services/pictureBookService';
import { pictureBooksActions } from '../states/pictureBooksState';
import { useT } from '../i18n';

interface HeroEditModalProps {
    visible: boolean;
    onClose: () => void;
    bookKey: number | null;
    currentHero: string;
    setIsLoading: (isLoading: boolean) => void;
}

export const HeroEditModal = (props: HeroEditModalProps) => {
    const { visible, onClose, bookKey, currentHero, setIsLoading } = props;
    const [hero, setHero] = useState('');
    const heroRef = useRef<HTMLTextAreaElement>(null);
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const t = useT();

    useEffect(() => {
        if (visible) {
            setHero(currentHero || '');
            // Focus on hero input
            setTimeout(() => {
                heroRef.current?.focus();
            }, 100);
        }
    }, [visible, currentHero]);

    const handleHeroChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        setHero(e.target.value);
    };

    const handleSaveHero = async () => {
        if (!bookKey) {
            return;
        }

        setIsLoading(true);
        try {
            await service.update(bookKey, { hero: hero });
            await refreshPictureBooks();
            handleCancel();
        } catch (error) {
            console.error('Hero update error:', error);
            alert('しゅじんこうの更新中にエラーが発生しました: ' + (error instanceof Error ? error.message : '不明なエラー'));
        } finally {
            setIsLoading(false);
        }
    };

    const handleCancel = () => {
        setHero('');
        onClose();
    };

    if (!visible) {
        return null;
    }

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-lg max-h-[90vh] transform transition-all flex flex-col">
                {/* Header */}
                <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:py-4 rounded-t-xl border-b flex justify-between items-center">
                    <h3 className="text-lg sm:text-xl font-bold text-gray-800">{t('しゅじんこうを　かえる')}</h3>
                    <button 
                        onClick={handleCancel}
                        className="bg-gray-200 hover:bg-gray-300 rounded-full p-2 transition duration-200 focus:outline-none"
                    >
                        <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                
                {/* Content */}
                <div className="p-4 sm:p-6 flex-1 min-h-0">
                    <div className="mt-2">
                        <textarea
                            ref={heroRef}
                            className="w-full border rounded py-2 px-3 text-black font-bold text-lg resize-none no-touch-callout"
                            value={hero}
                            onChange={handleHeroChange}
                            placeholder={t('しゅじんこうを　かいて　ください')}
                            rows={3}
                        />
                    </div>
                </div>
                
                {/* Footer */}
                <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:py-4 rounded-b-xl border-t flex-shrink-0 flex space-x-2">
                    <button
                        onClick={handleSaveHero}
                        className="flex-1 bg-green-500 hover:bg-green-700 text-white font-bold py-3 px-4 rounded-lg transition duration-200"
                        disabled={!hero.trim()}
                    >
                        {t('しゅじんこうを　かえる')}
                    </button>
                    <button
                        onClick={handleCancel}
                        className="flex-1 bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-4 rounded-lg transition duration-200"
                    >
                        {t('やっぱり やめる')}
                    </button>
                </div>
            </div>
        </div>
    );
};