import React from 'react';

interface ImageOnlyViewProps {
    imageKey: string | null;
    onImageClick?: () => void;
}

export const ImageOnlyView = (props: ImageOnlyViewProps) => {
    const { imageKey, onImageClick } = props;

    return (
        <div className="p-2 sm:p-4 relative flex-1 flex flex-col">
            <div className="flex flex-col items-center space-y-2 sm:space-y-4 text-base sm:text-lg flex-1">
                <div className="w-full sm:w-2/3 lg:w-1/3">
                    {imageKey ? (
                        <div 
                            className="cursor-pointer"
                            onClick={onImageClick}
                        >
                            <img
                                src={`./api/image/${imageKey}.png`}
                                alt="Generated Image"
                                className="w-full h-full object-cover rounded cursor-pointer hover:opacity-80 transition-opacity"
                            />
                        </div>
                    ) : (
                        <div 
                            className="cursor-pointer"
                            onClick={onImageClick}
                        >
                            <img
                                src={`./static/images/dummy.svg`}
                                alt="Click to select image"
                                className="w-full h-full object-cover rounded cursor-pointer hover:opacity-80 transition-opacity"
                            />
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};
