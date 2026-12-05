import React, { useState } from 'react';
import service from '../services/pictureBookService';
import { pictureBooksActions } from '../states/pictureBooksState';

interface ImageGenerationModalProps {
    visible: boolean;
    pageKey: number | null;
    onClose: () => void;
    setIsLoading: (isLoading: boolean) => void;
}

export const ImageGenerationModal = (props: ImageGenerationModalProps) => {
    const { visible, pageKey, onClose, setIsLoading } = props;
    const [prompt, setPrompt] = useState('');
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();

    const handlePromptChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        setPrompt(e.target.value);
    };

    const handleGenerateImage = async () => {
        if (!pageKey || !prompt.trim()) {
            return;
        }
        
        setIsLoading(true);
        try {
            await service.updatePage(pageKey, { prompt: prompt.trim() });
            await service.createImage(pageKey, { prompt: prompt.trim() });
            await refreshPictureBooks();
            setPrompt('');
            onClose();
        } catch (error) {
            console.error('Image generation error:', error);
            alert('画像の生成中にエラーが発生しました: ' + (error instanceof Error ? error.message : '不明なエラー'));
        } finally {
            setIsLoading(false);
        }
    };

    const handleCancel = () => {
        setPrompt('');
        onClose();
    };

    if (!visible) {
        return null;
    }

    return (
        <div className="fixed z-10 inset-0 overflow-y-auto select-none">
            <div className="flex items-center justify-center min-h-screen-mobile pt-4 px-4 pb-4 text-center">
                <div className="fixed inset-0 transition-opacity" aria-hidden="true">
                    <div className="absolute inset-0 bg-gray-500 opacity-75"></div>
                </div>
                <div className="inline-block align-middle bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all max-w-sm w-full">
                    <div className="bg-white px-4 pt-4 pb-3">
                        <div className="text-center w-full">
                            <h3 className="text-lg leading-6 font-medium text-gray-900 mb-3">
                                どんな　えを　つくる？
                            </h3>
                            <div className="mt-2">
                                <textarea
                                    className="w-full border rounded py-2 px-3 text-black font-bold text-base resize-none no-touch-callout"
                                    value={prompt}
                                    onChange={handlePromptChange}
                                    placeholder="えの　ないようを　かいて　ください"
                                    rows={3}
                                />
                            </div>
                        </div>
                    </div>
                    <div className="bg-gray-50 px-4 py-3 flex flex-col space-y-2">
                        <button
                            type="button"
                            className="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-orange-500 text-base font-medium text-white hover:bg-orange-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-orange-500"
                            onClick={handleGenerateImage}
                            disabled={!prompt.trim()}
                        >
                            えを つくる
                        </button>
                        <button
                            type="button"
                            className="w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
                            onClick={handleCancel}
                        >
                            やめる
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
};