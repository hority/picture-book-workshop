import React, { useState, useRef } from 'react'
import pictureBookService from '../services/pictureBookService';
import { pictureBooksActions } from '../states/pictureBooksState';
import { viewStateActions } from '../states/viewState';
interface PromptEditorProps{
    page: any;
    editingPromptPageKey: number | null;
    setEditingPromptPageKey: (key: number | null) => void;
    children?: React.ReactNode;
}
export const PromptEditor = (props: PromptEditorProps) => {
    const { page, editingPromptPageKey, setEditingPromptPageKey} = props;
    const editingPromptRef = useRef<HTMLTextAreaElement>(null);
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
    const refreshImageKeys = pictureBooksActions.useRefreshImageKeys();
    const setIsLoading = viewStateActions.useSetLoading();

    const handlePromptButtonClick = async (pageKey: number) => {
        if (editingPromptPageKey) {
            // await handlePromptEditComplete();
        }
        await handlePromptEditStart(pageKey);
    }

    const handlePromptEditStart = (pageKey: number) => {
        setEditingPromptPageKey(pageKey);
    }

    const handlePromptEditComplete = async () => {
        if (!editingPromptPageKey) {
            return;
        }
        setIsLoading(true);
        try{
            const newPrompt = editingPromptRef.current?.value;
            await pictureBookService.updatePage(editingPromptPageKey, { prompt: newPrompt });
            await pictureBookService.createImage(editingPromptPageKey, { prompt: newPrompt })
            setEditingPromptPageKey(null);
            await refreshPictureBooks();
            await refreshImageKeys();
        } finally {
            setIsLoading(false);
        }
    }

    return (
        <div className={editingPromptPageKey == page.key ? 'bg-yellow-200 p-4 rounded' : 'bg-white p-4 rounded'}>
        {editingPromptPageKey == page.key ? (
            <textarea
            ref={editingPromptRef}
            defaultValue={page.prompt}
            className="w-full text-xl no-touch-callout"
            rows={5}
            />
        ) : (
            <p
            className='text-xl overflow-auto whitespace-pre-wrap'
            >
            {page.prompt}
            </p>
        )}
        {editingPromptPageKey != page.key && (
            <div
                className='flex flex-col space-y-2 sm:space-y-0 sm:flex-row sm:space-x-4 sm:items-center'
            >
            <div
            className={`bg-blue-500 hover:bg-blue-700 text-white font-bold py-4 px-6 rounded transition duration-200 cursor-pointer w-full sm:w-48 mt-2 text-center`}
            onClick={() => handlePromptButtonClick(page.key)}>
            え を つくる
            </div>
            <div
                className='flex items-center text-sm justify-center sm:justify-start mt-2 sm:mt-0'
            >
            または
            </div>
            <div className="w-full sm:w-auto">
            {props.children}
            </div>
            </div>
        )}
        {editingPromptPageKey == page.key && (
            <div 
            className='flex flex-row space-x-2 sm:space-x-2'
            >
                <div
                    className={`bg-orange-500 hover:bg-orange-700 text-white font-bold py-4 px-6 rounded transition duration-200 cursor-pointer w-full sm:w-48 mt-2 text-center`}
                    onClick={handlePromptEditComplete}>
                    え を つくる
                </div>
                <div
                    className={`bg-blue-500 hover:bg-blue-700 text-white font-bold py-4 px-6 rounded transition duration-200 cursor-pointer w-full sm:w-48 mt-2 text-center`}
                    onClick={() => setEditingPromptPageKey(null)}>
                    やっぱり やめる
                </div>
            </div>
        )}
        </div>
    )
}