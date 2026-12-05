import React, { useState, useRef, useEffect } from 'react';
import service from '../services/pictureBookService';
import { pictureBooksActions } from '../states/pictureBooksState';

interface ImageEditorProps {
    editingImageKey: string | null;
    editingImageKeyPage: number | null;
    defaultPrompt: string | null;
    setEditingImageKey: (key: string|null) => void;
    setIsLoading: (isLoading: boolean) => void;
}

export const ImageEditor = (props: ImageEditorProps) => {
    const { editingImageKey, editingImageKeyPage, defaultPrompt, setEditingImageKey, setIsLoading } = props;
    const [history, setHistory] = useState<string[]>([]);
    const [historyIndex, setHistoryIndex] = useState(0);
    const [selection, setSelection] = useState<{ x: number, y: number, width: number, height: number } | null>(null);
    const startPointRef = useRef<{ x: number, y: number } | null>(null);
    const isEmptyRef = useRef<boolean>(true);
    const [prompt, setPrompt] = useState('');
    const [highFidelity, setHighFidelity] = useState(false);
    const imageRef = useRef<HTMLImageElement>(null);
    const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();

    // 編集対象が切り替わったら高精細オプションをリセット
    useEffect(() => {
        setHighFidelity(false);
    }, [editingImageKey]);

    useEffect(() => {
        if(!editingImageKey) {
            setSelection(null);
            setPrompt('');
            setHistory([]);
            setHistoryIndex(0);
        } else if (history.length === 0) {
            setHistory([editingImageKey]);
            setHistoryIndex(0);
            setPrompt('');
        }
    }, [editingImageKey, defaultPrompt, history.length]);

    const updateHistory = (newKey: string) => {
        const newHistory = history.slice(0, historyIndex + 1);
        newHistory.push(newKey);
        setHistory(newHistory);
        setHistoryIndex(newHistory.length - 1);
    };

    const handleMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
        const image = imageRef.current;
        if (!image) return;

        const rect = image.getBoundingClientRect();
        startPointRef.current = {
            x: e.clientX - rect.left,
            y: e.clientY - rect.top,
        };

        const handleMouseMove = (event: MouseEvent) => {
            if (!startPointRef.current || !imageRef.current) return;

            const rect = imageRef.current.getBoundingClientRect();
            const currentX = Math.min(Math.max(event.clientX - rect.left, 0), rect.width);
            const currentY = Math.min(Math.max(event.clientY - rect.top, 0), rect.height);

            // 開始点と現在のポインタの位置に基づいて、x, y, width, heightを計算
            const x = Math.min(currentX, startPointRef.current.x);
            const y = Math.min(currentY, startPointRef.current.y);
            const width = Math.abs(currentX - startPointRef.current.x);
            const height = Math.abs(currentY - startPointRef.current.y);

            // 選択範囲が画像の境界内に収まるように制約を適用
            const selection = {
                x: x,
                y: y,
                width: width,
                height: height
            };

            isEmptyRef.current = false;
            setSelection(selection);
        };

        const handleMouseUp = () => {
            if (isEmptyRef.current) {
                setSelection(null);
            }
            startPointRef.current = null;
            document.removeEventListener('mousemove', handleMouseMove);
            document.removeEventListener('mouseup', handleMouseUp);
            document.removeEventListener('touchmove', handleTouchMove);
            document.removeEventListener('touchend', handleTouchEnd);
        };

        const handleTouchMove = (event: TouchEvent) => {
            if (!startPointRef.current || !imageRef.current) return;
            event.preventDefault();

            const rect = imageRef.current.getBoundingClientRect();
            const touch = event.touches[0];
            const currentX = Math.min(Math.max(touch.clientX - rect.left, 0), rect.width);
            const currentY = Math.min(Math.max(touch.clientY - rect.top, 0), rect.height);

            // 開始点と現在のポインタの位置に基づいて、x, y, width, heightを計算
            const x = Math.min(currentX, startPointRef.current.x);
            const y = Math.min(currentY, startPointRef.current.y);
            const width = Math.abs(currentX - startPointRef.current.x);
            const height = Math.abs(currentY - startPointRef.current.y);

            // 選択範囲が画像の境界内に収まるように制約を適用
            const selection = {
                x: x,
                y: y,
                width: width,
                height: height
            };

            isEmptyRef.current = false;
            setSelection(selection);
        };

        const handleTouchEnd = () => {
            if (isEmptyRef.current) {
                setSelection(null);
            }
            startPointRef.current = null;
            document.removeEventListener('mousemove', handleMouseMove);
            document.removeEventListener('mouseup', handleMouseUp);
            document.removeEventListener('touchmove', handleTouchMove);
            document.removeEventListener('touchend', handleTouchEnd);
        };

        isEmptyRef.current = true;
        document.addEventListener('mousemove', handleMouseMove);
        document.addEventListener('mouseup', handleMouseUp);
        document.addEventListener('touchmove', handleTouchMove, { passive: false });
        document.addEventListener('touchend', handleTouchEnd);
    };

    const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
        const image = imageRef.current;
        if (!image) return;

        const rect = image.getBoundingClientRect();
        const touch = e.touches[0];
        startPointRef.current = {
            x: touch.clientX - rect.left,
            y: touch.clientY - rect.top,
        };

        const handleTouchMove = (event: TouchEvent) => {
            if (!startPointRef.current || !imageRef.current) return;
            event.preventDefault();

            const rect = imageRef.current.getBoundingClientRect();
            const touch = event.touches[0];
            const currentX = Math.min(Math.max(touch.clientX - rect.left, 0), rect.width);
            const currentY = Math.min(Math.max(touch.clientY - rect.top, 0), rect.height);

            // 開始点と現在のポインタの位置に基づいて、x, y, width, heightを計算
            const x = Math.min(currentX, startPointRef.current.x);
            const y = Math.min(currentY, startPointRef.current.y);
            const width = Math.abs(currentX - startPointRef.current.x);
            const height = Math.abs(currentY - startPointRef.current.y);

            // 選択範囲が画像の境界内に収まるように制約を適用
            const selection = {
                x: x,
                y: y,
                width: width,
                height: height
            };

            isEmptyRef.current = false;
            setSelection(selection);
        };

        const handleTouchEnd = () => {
            if (isEmptyRef.current) {
                setSelection(null);
            }
            startPointRef.current = null;
            document.removeEventListener('touchmove', handleTouchMove);
            document.removeEventListener('touchend', handleTouchEnd);
        };

        isEmptyRef.current = true;
        document.addEventListener('touchmove', handleTouchMove, { passive: false });
        document.addEventListener('touchend', handleTouchEnd);
    };

    const handleOkClick = async () => {
        if (editingImageKey && prompt && imageRef.current) {
            setIsLoading(true);
            // オリジナルの画像サイズに正規化
            const image = imageRef.current;
            const rect = image.getBoundingClientRect();
            const scaleX = image.naturalWidth / rect.width;
            const scaleY = image.naturalHeight / rect.height;
            
            let orgSelection;
            if (selection) {
                // 選択範囲がある場合
                orgSelection = {
                    x: Math.round(selection.x * scaleX),
                    y: Math.round(selection.y * scaleY),
                    width: Math.round(selection.width * scaleX),
                    height: Math.round(selection.height * scaleY),
                };
            } else {
                // 選択範囲がない場合は全体選択
                orgSelection = {
                    x: 0,
                    y: 0,
                    width: image.naturalWidth,
                    height: image.naturalHeight,
                };
            }

            try {
                const body = {
                    prompt: prompt,
                    left: orgSelection.x,
                    top: orgSelection.y,
                    width: orgSelection.width,
                    height: orgSelection.height,
                    ...(highFidelity ? { input_fidelity: 'high' } : {})
                };
                const result = await service.editImage(editingImageKey, body);
                if(result.key) {
                    updateHistory(result.key.toString());
                    setEditingImageKey(result.key.toString());
                }
            } catch (error) {
                console.error('Image edit error:', error);
                alert('画像の編集中にエラーが発生しました: ' + (error instanceof Error ? error.message : '不明なエラー'));
            } finally {
                setIsLoading(false);
            }
        }
    };

    const undo = () => {
        if (historyIndex > 0) {
            setEditingImageKey(history[historyIndex - 1]);
            setHistoryIndex(historyIndex - 1);
        }
    };

    const redo = () => {
        if (historyIndex < history.length - 1) {
            setEditingImageKey(history[historyIndex + 1]);
            setHistoryIndex(historyIndex + 1);
        }
    };

    const handlePromptChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        setPrompt(e.target.value);
    };

    const handleImageEditComplete = async () => {
        if(!editingImageKeyPage) {
            return;
        }
        setIsLoading(true);
        try{
            await service.updatePage(editingImageKeyPage, {image_url: editingImageKey});
            await refreshPictureBooks();
            setEditingImageKey(null);
        } finally {
            setIsLoading(false);
        }
    }
    return (
        <>
        {editingImageKey && (
            <div className="fixed z-10 inset-0 overflow-y-auto select-none">
                <div className="flex items-end justify-center min-h-screen-mobile pt-4 px-4 pb-20 text-center ">
                    <div className="fixed inset-0 transition-opacity" aria-hidden="true">
                        <div className="absolute inset-0 bg-gray-500 opacity-75"></div>
                    </div>
                    <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all my-8 align-middle max-w-2xl w-full max-h-[85svh] flex flex-col">
                        <div className="font-bold py-2 px-4 flex justify-between flex-shrink-0">
                            <button className="bg-red-500 hover:bg-red-700 text-white font-bold py-3 px-4 rounded text-base" onClick={undo}>
                                もとにもどす
                            </button>
                            <button className="bg-green-500 hover:bg-green-700 text-white font-bold py-3 px-4 rounded text-base" onClick={redo}>
                                やりなおす
                            </button>
                        </div>
                        <div className="flex justify-center w-full flex-1 min-h-0">
                            <div
                                onMouseDown={handleMouseDown}
                                onTouchStart={handleTouchStart}
                                className="relative flex items-center justify-center"
                                style={{ width: 'fit-content', margin: '0 auto' }}
                            >
                                <img
                                    ref={imageRef}
                                    src={`./api/image/${editingImageKey}.png`}
                                    alt="Image"
                                    className="object-contain rounded max-w-full max-h-full w-auto h-auto"
                                    draggable="false"
                                />
                                {selection && (
                                    <>
                                        <div style={{
                                            position: 'absolute',
                                            left: `${selection.x}px`,
                                            top: `${selection.y}px`,
                                            width: `${selection.width}px`,
                                            height: `${selection.height}px`,
                                            border: '2px dashed blue',
                                            backgroundColor: 'rgba(135, 206, 235, 0.2)', // 半透明のオーバーレイ
                                        }}></div>
                                    </>
                                )}
                            </div>
                        </div>
                        <div className="bg-white px-4 py-3 flex-shrink-0">
                            <div>
                                <div className="mt-2 flex flex-col sm:flex-row sm:justify-between space-y-2 sm:space-y-0 sm:space-x-2">
                                    <textarea
                                        className="border rounded py-2 px-3 text-black font-bold text-lg sm:text-xl flex-grow resize-none no-touch-callout"
                                        value={prompt}
                                        onChange={handlePromptChange}
                                        placeholder="どんな　えに　する？"
                                        rows={2}
                                    />
                                    <button
                                        type="button"
                                        onClick={handleOkClick}
                                        className="inline-flex items-center justify-center w-full sm:w-16 rounded-md border border-transparent shadow-sm px-4 py-2 bg-blue-600 text-base font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                                    >
                                        OK
                                    </button>

                                </div>
                                <div className="mt-2 flex items-center">
                                    <label className="inline-flex items-center text-base">
                                        <input
                                            type="checkbox"
                                            className="form-checkbox"
                                            checked={highFidelity}
                                            onChange={(e) => setHighFidelity(e.target.checked)}
                                        />
                                        <span className="ml-1">くっきり</span>
                                    </label>
                                </div>
                            </div>
                        </div>
                        <div className="bg-gray-50 px-4 py-2 flex flex-row justify-end space-x-2 flex-shrink-0">
                            <button
                                className="bg-orange-500 hover:bg-orange-700 text-white font-bold py-3 px-4 rounded text-base"
                                onClick={handleImageEditComplete}
                            >
                                この え にする
                            </button>
                            <button
                                className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-4 rounded text-base"
                                onClick={() => {
                                    if (setEditingImageKey) {
                                        setEditingImageKey(null);
                                    }
                                }}
                            >
                                やっぱり やめる
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        )}
        </>
    );
};
