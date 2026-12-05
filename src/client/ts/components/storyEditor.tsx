import React, { useState, useRef } from 'react'
import pictureBookService from '../services/pictureBookService';
import { pictureBooksActions } from '../states/pictureBooksState';
import { viewStateActions } from '../states/viewState';
interface StoryEditorProps {
    page: any;
    editingStoryPageKey: number | null;
    setEditingStoryPageKey: (key: number | null) => void;
    compactMode?: boolean;
}
export const StoryEditor = (props: StoryEditorProps) => {
    const { page, editingStoryPageKey, setEditingStoryPageKey, compactMode = false } = props;
    const editingStoryRef = useRef<HTMLTextAreaElement>(null);
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const setIsLoading = viewStateActions.useSetLoading();

    const handleStoryButtonClick = async (pageKey: number) => {
        console.log('Story click event triggered for page:', pageKey);
        if(editingStoryPageKey && editingStoryPageKey !== pageKey) {
            await handleStoryEditComplete();
        }
        if(editingStoryPageKey !== pageKey) {
            await handleStoryEditStart(pageKey);
        }
    }

    const handleStoryEditStart = (pageKey: number) => {
        setEditingStoryPageKey(pageKey);
    }

    const handleStoryEditComplete = async () => {
        if(!editingStoryPageKey) {
            return;
        }
        setIsLoading(true);
        try{
            const newStory = editingStoryRef.current?.value;
            await pictureBookService.updatePage(editingStoryPageKey, {story: newStory});
            setEditingStoryPageKey(null);
            await refreshPictureBooks();
        } finally {
            setIsLoading(false);
        }
    }

    return (
        <div className={editingStoryPageKey == page.key ? 'bg-yellow-200 p-4 rounded' : 'bg-white p-4 rounded'}>
        {editingStoryPageKey == page.key ? (
            <textarea
            ref={editingStoryRef} 
            defaultValue={page.story} 
            className={`w-full ${compactMode ? 'text-lg' : 'text-xl'}`}
            rows={compactMode ? 3 : 5}
            />
        ) : (
            <p
            className={`overflow-auto whitespace-pre-wrap cursor-pointer hover:bg-blue-50 active:bg-blue-100 transition-colors border-2 border-dashed border-transparent hover:border-blue-300 rounded p-2 ${
                compactMode 
                    ? 'text-lg max-h-32 overflow-y-auto' 
                    : 'text-xl'
            }`}
            onClick={() => handleStoryButtonClick(page.key)}
            title="クリックしてお話を変える"
            >
            {page.story}
            </p>
        )}
        {editingStoryPageKey != page.key && (
            <div
            className={`bg-blue-500 hover:bg-blue-700 text-white font-bold ${
                compactMode ? 'py-2 px-4 text-sm' : 'py-4 px-6'
            } rounded transition duration-200 cursor-pointer w-full sm:w-48 mt-2 text-center`}
            onClick={() => handleStoryButtonClick(page.key)}>
            おはなし を かえる
            </div>
        )}
        {editingStoryPageKey == page.key && (
            <div 
            className='flex flex-row space-x-2 sm:space-x-2'
            >
            <div
                className={`bg-orange-500 hover:bg-orange-700 text-white font-bold ${
                    compactMode ? 'py-2 px-4 text-sm' : 'py-4 px-6'
                } rounded transition duration-200 cursor-pointer w-full sm:w-48 mt-2 text-center`}
                onClick={handleStoryEditComplete}>
                おはなし を かえる
            </div>
            <div
                className={`bg-blue-500 hover:bg-blue-700 text-white font-bold ${
                    compactMode ? 'py-2 px-4 text-sm' : 'py-4 px-6'
                } rounded transition duration-200 cursor-pointer w-full sm:w-48 mt-2 text-center`}
                onClick={() => setEditingStoryPageKey(null)}>
                やっぱり やめる
            </div>
            </div>
        )}
        </div>
    )
}