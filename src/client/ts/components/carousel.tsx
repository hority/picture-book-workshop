import React, { useEffect, useState, useRef } from 'react';
import { pictureBooksActions, pictureBooksSelectors } from '../states/pictureBooksState';
import pictureBookService from '../services/pictureBookService';
import { useT } from '../i18n';

interface CarouselProps {
    editingImagePageKey?: number | null;
    setEditingImagePageKey?: (key: number | null) => void;
    setIsLoading?: (isLoading: boolean) => void;
    onImageSelected? : (imageKey: string|null) => void;
}

export const Carousel = (props: CarouselProps) => {
    const { editingImagePageKey, setEditingImagePageKey, setIsLoading, onImageSelected } = props;
    const imageKeys = pictureBooksSelectors.useImageKeys();
    const refreshImageKeys = pictureBooksActions.useRefreshImageKeys();
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const [selectedImageKey, setSelectedImageKey] = useState<string | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);
    const t = useT();

    const handleCameraClick = () => {
        fileInputRef.current?.click();
    };

    const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) {
            return;
        }
        if (setIsLoading) {
            setIsLoading(true);
        }
        try {
            const result = await pictureBookService.uploadImage(file);
            await refreshImageKeys();
            if (editingImagePageKey !== undefined && editingImagePageKey !== null && setEditingImagePageKey) {
                await pictureBookService.updatePage(editingImagePageKey, { image_url: result.key });
                await refreshPictureBooks();
                handleClose();
            } else if (onImageSelected) {
                onImageSelected(result.key);
            }
        } catch (error) {
            console.error('Image upload error:', error);
            alert('画像のアップロード中にエラーが発生しました');
        } finally {
            if (setIsLoading) {
                setIsLoading(false);
            }
            e.target.value = '';
        }
    };

    useEffect(() => {
        refreshImageKeys();
        // Reset selection when modal is opened
        setSelectedImageKey(null);
    }, [refreshImageKeys, onImageSelected, editingImagePageKey]);

    const handleImageClick = (imageKey: string) => {
        if (selectedImageKey === imageKey) {
            // Second tap - confirm selection
            handleImageEditComplete(imageKey);
        } else {
            // First tap - highlight image
            setSelectedImageKey(imageKey);
        }
    };

    const handleImageEditComplete = async (imageKey: string) => {
        if(onImageSelected) {
            onImageSelected(imageKey);
            return;
        }

        if(!editingImagePageKey || !setEditingImagePageKey || !setIsLoading) {
            return;
        }
        setIsLoading(true);
        try{
            await pictureBookService.updatePage(editingImagePageKey, {image_url: imageKey});
            setEditingImagePageKey(null);
            await refreshPictureBooks();
        } finally {
            setIsLoading(false);
        }
    }

    const handleClose = () => {
        setSelectedImageKey(null);
        if(onImageSelected) {
            onImageSelected(null);
        }
        if(setEditingImagePageKey) {
            setEditingImagePageKey(null);
        }
    }

    return (
        <>
        { (editingImagePageKey || onImageSelected) && (
            <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
                <div className="bg-white rounded-xl shadow-2xl w-full max-w-4xl max-h-[90vh] h-full sm:h-auto transform transition-all flex flex-col">
                    {/* Header */}
                    <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:py-4 rounded-t-xl border-b flex justify-between items-center">
                        <h3 className="text-lg sm:text-xl font-bold text-gray-800">{t('えを えらぶ')}</h3>
                        <button 
                            onClick={handleClose}
                            className="bg-gray-200 hover:bg-gray-300 rounded-full p-2 transition duration-200 focus:outline-none"
                        >
                            <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                            </svg>
                        </button>
                    </div>
                    
                    {/* Content */}
                    <div className="p-4 sm:p-6 overflow-y-auto flex-1 min-h-0">
                        <input
                            type="file"
                            accept="image/*"
                            ref={fileInputRef}
                            onChange={handleFileChange}
                            className="hidden"
                        />
                        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
                            <div
                                className="relative cursor-pointer hover:shadow-lg"
                                onClick={handleCameraClick}
                            >
                                <div className="w-full aspect-square flex items-center justify-center bg-gray-200 rounded-lg shadow-md">
                                    <svg
                                        className="w-10 h-10 text-gray-600"
                                        fill="none"
                                        stroke="currentColor"
                                        viewBox="0 0 24 24"
                                    >
                                        <path
                                            strokeLinecap="round"
                                            strokeLinejoin="round"
                                            strokeWidth="2"
                                            d="M3 7h2l2-3h10l2 3h2a2 2 0 012 2v10a2 2 0 01-2 2H3a2 2 0 01-2-2V9a2 2 0 012-2z"
                                        />
                                        <circle cx="12" cy="13" r="3" />
                                    </svg>
                                </div>
                            </div>
                            {imageKeys.map((imageKey) => (
                                <div 
                                    key={imageKey} 
                                    className={`relative cursor-pointer transition-all duration-200 ${
                                        selectedImageKey === imageKey 
                                            ? 'ring-4 ring-orange-500 ring-opacity-75 transform scale-105' 
                                            : 'hover:shadow-lg'
                                    }`}
                                    onClick={() => handleImageClick(imageKey)}
                                >
                                    <img
                                        src={`./api/image/${imageKey}.png`}
                                        alt="Image"
                                        className="w-full aspect-square object-cover rounded-lg shadow-md transition-shadow duration-200"
                                    />
                                    {selectedImageKey === imageKey && (
                                        <div className="absolute inset-0 bg-black bg-opacity-50 rounded-lg flex items-center justify-center">
                                            <div className="bg-orange-500 text-white font-bold py-2 px-4 rounded text-sm">
                                                {t('この え にする')}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>
                    
                    {/* Footer */}
                    <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:py-4 rounded-b-xl border-t flex-shrink-0">
                        <button
                            onClick={handleClose}
                            className="w-full bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-4 rounded-lg transition duration-200"
                        >
                            {t('やっぱり やめる')}
                        </button>
                    </div>
                </div>
            </div>
        )}
        </>
  );
};