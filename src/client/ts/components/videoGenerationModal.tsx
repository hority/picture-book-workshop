import React, { useEffect, useState } from 'react';
import service from '../services/pictureBookService';
import { PictureBook, Page } from '../types';
import { pictureBooksSelectors } from '../states/pictureBooksState';

interface CacheInfo {
    key: number;
    page_number: string;
    exists: boolean;
    url?: string;
    player_url?: string;
}

interface FinalVideoStatus {
    exists: boolean;
    url?: string;
    player_url?: string;
}

interface VideoGenerationModalProps {
    visible: boolean;
    onClose: () => void;
    bookKey: number;
    onGenerate: () => void;
}

export const VideoGenerationModal = (props: VideoGenerationModalProps) => {
    const { visible, onClose, bookKey, onGenerate } = props;
    const [status, setStatus] = useState<CacheInfo[]>([]);
    const [bookVideo, setBookVideo] = useState<FinalVideoStatus>({ exists: false });
    const [loading, setLoading] = useState(false);
    const [loadingPage, setLoadingPage] = useState<number | null>(null);
    const [loadingBook, setLoadingBook] = useState(false);

    const loadStatus = async () => {
        setLoading(true);
        try {
            const [pages, video] = await Promise.all([
                service.listVideoCache(bookKey),
                service.getFinalVideoStatus(bookKey)
            ]);
            const pagesWithUrl: CacheInfo[] = await Promise.all(
                pages.map(async (p) => {
                    if (p.exists) {
                        try {
                            const { url, player_url } = await service.getPageVideoUrl(p.key);
                            return { ...p, url, player_url };
                        } catch {
                            return p;
                        }
                    }
                    return p;
                })
            );
            setStatus(pagesWithUrl);
            setBookVideo(video);
        } catch (e) {
            console.error('cache status error', e);
            alert('キャッシュ情報の取得に失敗しました');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (visible) {
            loadStatus();
        }
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [visible, bookKey]);

    const handleDelete = async (pageKey: number) => {
        if (!window.confirm('キャッシュを削除しますか？')) return;
        setLoadingPage(pageKey);
        try {
            await service.deletePageVideo(pageKey);
            await loadStatus();
        } catch (e) {
            console.error('delete cache error', e);
            alert('削除に失敗しました');
        } finally {
            setLoadingPage(null);
        }
    };


    const handleCreate = async (pageKey: number) => {
        setLoadingPage(pageKey);
        try {
            await service.getPageVideoUrl(pageKey);
            await loadStatus();
        } catch (e) {
            console.error('create cache error', e);
            alert('生成に失敗しました');
        } finally {
            setLoadingPage(null);
        }
    };


    const handleDeleteBook = async () => {
        if (!window.confirm('キャッシュを削除しますか？')) return;
        setLoadingBook(true);
        try {
            await service.deleteFinalVideo(bookKey);
            await loadStatus();
        } catch (e) {
            console.error('delete book video error', e);
            alert('削除に失敗しました');
        } finally {
            setLoadingBook(false);
        }
    };

    if (!visible) return null;

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-md max-h-[90vh] h-full sm:h-auto transform transition-all flex flex-col">
                <div className="bg-gray-50 px-4 py-3 rounded-t-xl border-b flex justify-between items-center">
                    <h3 className="text-lg font-bold text-gray-800">どうが</h3>
                    <button onClick={onClose} className="bg-gray-200 hover:bg-gray-300 rounded-full p-2">
                        <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                <div className="p-4 flex-1 overflow-y-auto min-h-0 space-y-4">
                    {loading ? (
                        <div className="text-center">読み込み中...</div>
                    ) : (
                        <>
                            <div>
                                <h4 className="font-bold mb-1">けつごうどうが</h4>
                                {loadingBook ? (
                                    <div className="text-sm text-gray-500">処理中...</div>
                                ) : bookVideo.exists && bookVideo.player_url ? (
                                    <div className="flex items-center space-x-2">
                                        <a href={bookVideo.player_url} target="_blank" rel="noopener noreferrer" className="bg-blue-500 hover:bg-blue-700 text-white rounded px-4 py-2 text-sm">
                                            みる
                                        </a>
                                        <button onClick={handleDeleteBook} className="bg-red-500 hover:bg-red-700 text-white rounded px-4 py-2 text-sm">けす</button>
                                    </div>
                                ) : (
                                    <button onClick={() => { onClose(); onGenerate(); }} className="bg-orange-500 text-white rounded px-3 py-1 text-sm">つくる</button>
                                )}
                            </div>
                            <div>
                                <h4 className="font-bold mb-1">ぺーじどうが</h4>
                                <ul className="space-y-2">
                                    {status.map((s) => (
                                        <li key={s.key} className="flex justify-between items-center">
                                            <span>ページ {s.page_number}</span>
                                            {loadingPage === s.key ? (
                                                <span className="text-sm text-gray-500">処理中...</span>
                                            ) : s.exists && s.player_url ? (
                                                <div className="flex items-center space-x-2">
                                                    <a href={s.player_url} target="_blank" rel="noopener noreferrer" className="bg-blue-500 hover:bg-blue-700 text-white rounded px-4 py-2 text-sm">みる</a>
                                                    <button onClick={() => handleDelete(s.key)} className="bg-red-500 hover:bg-red-700 text-white rounded px-4 py-2 text-sm">けす</button>
                                                </div>
                                            ) : (
                                                <button onClick={() => handleCreate(s.key)} className="bg-orange-500 text-white rounded px-3 py-1 text-sm">つくる</button>
                                            )}
                                        </li>
                                    ))}
                                </ul>
                            </div>
                        </>
                    )}
                </div>
                <div className="bg-gray-50 px-4 py-3 rounded-b-xl border-t flex">
                    <button onClick={onClose} className="flex-1 bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-4 rounded-lg">とじる</button>
                </div>
            </div>
        </div>
    );
};

export default VideoGenerationModal;
