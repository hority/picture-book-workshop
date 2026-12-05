import React, { useState } from 'react';
import { ImageStyle } from '../services/imageStyleService';
import { useT } from '../i18n';

interface StyleSelectionModalProps {
    visible: boolean;
    onClose: () => void;
    currentStyle: string;
    onStyleSelected: (style: string) => void;
    availableStyles: ImageStyle[];
}

export const StyleSelectionModal = (props: StyleSelectionModalProps) => {
    const { visible, onClose, currentStyle, onStyleSelected, availableStyles } = props;
    const [selectedStyle, setSelectedStyle] = useState<string | null>(null);
    const t = useT();
    const translateStyleName = (name: string) => t(name);

    if (!visible) {
        return null;
    }

    const handleStyleClick = (style: string) => {
        if (selectedStyle === style) {
            // Second tap - confirm selection
            onStyleSelected(style);
            onClose();
        } else {
            // First tap - highlight style
            setSelectedStyle(style);
        }
    };

    const handleClose = () => {
        setSelectedStyle(null);
        onClose();
    };

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl max-h-[90vh] h-full sm:h-auto transform transition-all flex flex-col">
                {/* Header */}
                <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:py-4 rounded-t-xl border-b flex justify-between items-center">
                    <h3 className="text-lg sm:text-xl font-bold text-gray-800">{t('スタイルを えらぶ')}</h3>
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
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                        {availableStyles.map((style) => (
                            <div 
                                key={style.id} 
                                className={`relative cursor-pointer transition-all duration-200 ${
                                    selectedStyle === style.name 
                                        ? 'ring-4 ring-green-500 ring-opacity-75 transform scale-105' 
                                        : currentStyle === style.name
                                        ? 'ring-2 ring-blue-500 ring-opacity-50'
                                        : 'hover:shadow-lg'
                                }`}
                                onClick={() => handleStyleClick(style.name)}
                            >
                                <div className="w-full aspect-square bg-gray-200 rounded-lg shadow-md flex flex-col items-center justify-center p-4">
                                    {/* Style image or placeholder */}
                                    <div className="w-full h-3/4 bg-gray-300 rounded-lg mb-2 flex items-center justify-center">
                                        {style.image_url ? (
                                            <img 
                                                src={style.image_url} 
                                                alt={style.name}
                                                className="w-full h-full object-cover rounded-lg"
                                            />
                                        ) : (
                                            <svg className="w-8 h-8 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 21a4 4 0 01-4-4V5a2 2 0 012-2h4a2 2 0 012 2v12a4 4 0 01-4 4zM21 5a2 2 0 00-2-2h-4a2 2 0 00-2 2v12a4 4 0 004 4h4a2 2 0 002-2V5z" />
                                            </svg>
                                        )}
                                    </div>
                                    <span className="text-xs font-bold text-gray-700 text-center">{translateStyleName(style.name)}</span>
                                </div>
                                {selectedStyle === style.name && (
                                    <div className="absolute inset-0 bg-black bg-opacity-50 rounded-lg flex items-center justify-center">
                                        <div className="bg-green-500 text-white font-bold py-2 px-4 rounded text-sm">
                                            {t('この スタイル にする')}
                                        </div>
                                    </div>
                                )}
                                {currentStyle === style.name && selectedStyle !== style.name && (
                                    <div className="absolute -top-1 -right-1 bg-blue-500 text-white rounded-full w-6 h-6 flex items-center justify-center text-xs font-bold">
                                        ✓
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
    );
};
