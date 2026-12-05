import React, { useState, useEffect, useCallback } from 'react';
import userService from '../services/userService';
import { PictureBook } from '../types';
import pictureBookService from '../services/pictureBookService';
import { viewStateActions } from '../states/viewState';
import { PrintSelectionModal } from './printSelectionModal';
import LoadingIndicator from './loading';
import BooksTable from './booksTable';

interface User {
    key: number;
    id: string;
    name: string;
}

interface Settings {
    imageGenerator: string;
    chatModel: string;
    imageModel?: string;
    chatModelOptions?: string[];
    imageModelOptions?: string[];
    imageSize: string;
    imageQuality: string;
    imageQualityOptions?: string[];
    customText?: string;
}

const Admin: React.FC = () => {
    const [users, setUsers] = useState<User[]>([]);
    const [showModal, setShowModal] = useState(false);
    const [editUser, setEditUser] = useState<User | null>(null);
    const [newId, setNewId] = useState("");
    const [newName, setNewName] = useState("");
    const [newPassword, setNewPassword] = useState("");
    const [pictureBooks, setPictureBooks] = useState<PictureBook[]>([]);
    const [logs, setLogs] = useState<string[]>([]);
    const [isLoading, setIsLoading] = useState(false);
    const [showCancel, setShowCancel] = useState(false);
    const [settings, setSettings] = useState<Settings | null>(null);
    const [chatModelInput, setChatModelInput] = useState('');
    const [imageModelInput, setImageModelInput] = useState('');
    const [imageQualityInput, setImageQualityInput] = useState('low');
    const [customTextInput, setCustomTextInput] = useState('');
    const [isSavingSettings, setIsSavingSettings] = useState(false);
    const [settingsMessage, setSettingsMessage] = useState<string | null>(null);
    const [includeDeletedUsers, setIncludeDeletedUsers] = useState(false);
    const [includeDeletedBooks, setIncludeDeletedBooks] = useState(false);
    const [copiedToClipboard, setCopiedToClipboard] = useState(false);
    const [isPrintModalOpen, setIsPrintModalOpen] = useState(false);
    const [selectedBookForPrint, setSelectedBookForPrint] = useState<PictureBook | null>(null);
    const setAdminViewMode = viewStateActions.useSetAdminViewMode();

    const refreshData = useCallback(async () => {
        const list = await userService.getList(includeDeletedUsers);
        setUsers(list);
        const all = await pictureBookService.listAll(includeDeletedBooks);
        setPictureBooks(all);
    }, [includeDeletedUsers, includeDeletedBooks]);

    useEffect(() => {
        (async () => {
            await refreshData();
            await fetchLogs();
            await fetchSettings();
        })();
    }, [refreshData]);

    const handleNew = () => {
        setNewId("");
        setNewName("");
        setNewPassword("");
        setEditUser(null);
        setShowModal(true);
    }

    const handleEdit = (user: User) => {
        setEditUser(user);
        setNewId(user.id);
        setNewName(user.name);
        setNewPassword("");
        setShowModal(true);
    };

    const handleUpdate = async () => {
        try {
            if (!editUser) {
                await handleNewUser();
            } else {
                await userService.update(editUser.key, {
                    id: newId,
                    name: newName,
                    password: newPassword
                });
            }
            setShowModal(false);
            await refreshData();
        } catch (error) {
            console.error('Failed to update user:', error);
        }
    };

    const handleNewUser = async () => {
        await userService.add({
            id: newId,
            name: newName,
            password: newPassword
        });

        setShowModal(false);
    };

    const executePrint = async (orientation: 'portrait' | 'landscape', color: string) => {
        if (!selectedBookForPrint) return;
        const query = `?borderColor=${encodeURIComponent(color)}`;
        const pdfUrl = orientation === 'portrait'
            ? `./api/picturebook/${selectedBookForPrint.key}.pdf${query}`
            : `./api/picturebook/${selectedBookForPrint.key}-landscape.pdf${query}`;

        setIsLoading(true);
        try {
            const response = await fetch(pdfUrl);
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);

            const link = document.createElement('a');
            link.href = url;
            link.download = `${selectedBookForPrint.title}${orientation === 'landscape' ? '-横' : ''}.pdf`;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            window.URL.revokeObjectURL(url);
        } finally {
            setIsLoading(false);
        }
    };

    const handlePrintButtonClick = (book: PictureBook) => {
        setSelectedBookForPrint(book);
        setIsPrintModalOpen(true);
    };

    const fetchLogs = async () => {
        try {
            setIsLoading(true);
            const response = await fetch('./api/admin/logs');
            const data = await response.json();
            if (data.logs) {
                setLogs(data.logs);
                setTimeout(() => {
                    const logContainer = document.getElementById('log-container');
                    if (logContainer) {
                        logContainer.scrollTop = logContainer.scrollHeight;
                    }
                }, 100);
            }
        } catch (error) {
            console.error('Failed to fetch logs:', error);
        } finally {
            setIsLoading(false);
        }
    };

    const fetchSettings = async () => {
        try {
            const response = await fetch('./api/admin/settings');
            const data = await response.json();
            setSettings(data);
            setChatModelInput(data.chatModel ?? '');
            setImageModelInput(data.imageModel ?? 'gpt-image-2');
            setImageQualityInput(data.imageQuality ?? 'low');
            setCustomTextInput(data.customText ?? '');
            setSettingsMessage(null);
        } catch (error) {
            console.error('Failed to fetch settings:', error);
            setSettingsMessage('設定の取得に失敗しました');
        }
    };

    const copyLogsToClipboard = () => {
        const logText = logs.join('');
        navigator.clipboard.writeText(logText).then(() => {
            setCopiedToClipboard(true);
            setTimeout(() => setCopiedToClipboard(false), 2000);
        }).catch(err => {
            console.error('Failed to copy logs: ', err);
        });
    };

    const saveSettings = async () => {
        try {
            setIsSavingSettings(true);
            setSettingsMessage(null);
            const response = await fetch('./api/admin/settings', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    chatModel: chatModelInput,
                    imageModel: imageModelInput,
                    imageQuality: imageQualityInput,
                    customText: customTextInput,
                }),
            });

            const result = await response.json();
            if (!response.ok) {
                const allowed = result?.allowed ? ` (${result.allowed.join(', ')})` : '';
                throw new Error((result?.error ?? '設定の保存に失敗しました') + allowed);
            }

            setSettingsMessage('設定を保存しました');
            await fetchSettings();
        } catch (error) {
            console.error('Failed to save settings:', error);
            setSettingsMessage(error instanceof Error ? error.message : '設定の保存に失敗しました');
        } finally {
            setIsSavingSettings(false);
        }
    };

    useEffect(() => {
        let timer: NodeJS.Timeout | undefined;
        if (isLoading) {
            timer = setTimeout(() => setShowCancel(true), 120000);
        } else {
            setShowCancel(false);
        }
        return () => {
            if (timer) clearTimeout(timer);
        };
    }, [isLoading]);

    return (
        <>
            <style>
                {`
                    .admin-grid {
                        display: grid;
                        grid-template-columns: 1fr 1fr;
                        grid-template-rows: 1fr 1fr;
                        gap: 1rem;
                        height: calc(100vh - 7rem);
                        margin: 1rem;
                    }
                    
                    /* モバイル対応: 縦並びレイアウト */
                    @media (max-width: 768px) {
                        .admin-grid {
                            grid-template-columns: 1fr;
                            grid-template-rows: auto auto auto auto;
                            height: auto;
                            margin: 0.5rem;
                            gap: 0.5rem;
                        }
                        .grid-panel {
                            min-height: 250px;
                        }
                    }
                    
                    .grid-panel {
                        background: white;
                        border-radius: 0.5rem;
                        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1);
                        padding: 1rem;
                        display: flex;
                        flex-direction: column;
                        overflow: hidden;
                    }
                    .panel-content {
                        flex: 1;
                        overflow: auto;
                        min-height: 0;
                    }
                    .action-button {
                        min-width: 120px;  /* ボタンの最小幅を設定 */
                    }
                    
                    /* モバイルでのテーブル対応 */
                    @media (max-width: 640px) {
                        .mobile-table {
                            font-size: 0.875rem;
                        }
                        .mobile-table th,
                        .mobile-table td {
                            padding: 0.5rem 0.25rem;
                        }
                    }
                `}
            </style>
            <div className="h-screen-mobile w-full flex flex-col">
                <LoadingIndicator
                    visible={isLoading}
                    showCancel={showCancel}
                    onCancel={() => setIsLoading(false)}
                />
                {/* ヘッダー */}
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center p-4 gap-4">
                    <div className="flex flex-col sm:flex-row items-start sm:items-center gap-2 sm:gap-8">
                        <h1 className="text-xl font-bold">管理画面</h1>
                        <button
                            onClick={() => {
                                location.reload();  // ページ全体をリロード
                            }}
                            className="action-button bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-4 sm:px-8 rounded text-sm sm:text-base"
                        >
                            再読み込み
                        </button>
                        <button
                            onClick={() => {
                                location.href = './style-admin';
                            }}
                            className="action-button bg-orange-500 hover:bg-orange-700 text-white font-bold py-2 px-4 sm:px-8 rounded text-sm sm:text-base"
                        >
                            スタイル管理
                        </button>
                        <button
                            onClick={() => {
                                location.href = './magicqr/admin';
                            }}
                            className="action-button bg-purple-500 hover:bg-purple-700 text-white font-bold py-2 px-4 sm:px-8 rounded text-sm sm:text-base"
                        >
                            Magic QR管理
                        </button>
                        <button
                            onClick={() => {
                                location.href = './usage';
                            }}
                            className="action-button bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-4 sm:px-8 rounded text-sm sm:text-base"
                        >
                            使用量サマリ
                        </button>
                        <button
                            onClick={() => {
                                setAdminViewMode('general');
                            }}
                            className="action-button bg-green-500 hover:bg-green-700 text-white font-bold py-2 px-4 sm:px-8 rounded text-sm sm:text-base"
                        >
                            一般画面
                        </button>
                    </div>
                    <button
                        onClick={() => {
                            location.href = "./logout";
                        }}
                        className="bg-red-500 hover:bg-red-700 text-white font-bold py-2 px-4 rounded text-sm sm:text-base"
                    >
                        Logout
                    </button>
                </div>

                {/* グリッドレイアウト */}
                <div className="admin-grid">
                    {/* ユーザー管理（左上） */}
                    <div className="grid-panel">
                        <div className="flex justify-between items-center mb-4">
                            <div className="flex items-center gap-4">
                                <h2 className="text-xl font-bold">ユーザー管理</h2>
                                <label className="flex items-center space-x-2">
                                    <input
                                        type="checkbox"
                                        checked={includeDeletedUsers}
                                        onChange={(e) => setIncludeDeletedUsers(e.target.checked)}
                                        className="form-checkbox h-5 w-5 text-blue-600"
                                    />
                                    <span className="text-gray-700">削除済みも表示</span>
                                </label>
                            </div>
                            <button 
                                onClick={handleNew} 
                                className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded"
                            >
                                新規
                            </button>
                        </div>
                        <div className="panel-content">
                            <table className="min-w-full divide-y divide-gray-200 mobile-table">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-2 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">ID</th>
                                        <th className="px-2 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Name</th>
                                        <th className="px-2 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {users.map((user) => (
                                        <tr key={user.key}>
                                            <td className="px-2 sm:px-6 py-4 whitespace-nowrap text-sm">{user.id}</td>
                                            <td className="px-2 sm:px-6 py-4 whitespace-nowrap text-sm">{user.name}</td>
                                            <td className="px-2 sm:px-6 py-4 whitespace-nowrap">
                                                <button onClick={() => handleEdit(user)} className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-1 px-2 sm:py-2 sm:px-4 rounded text-xs sm:text-sm">
                                                    編集
                                                </button>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>

                    {/* 絵本一覧（右上） */}
                    <div className="grid-panel">
                        <div className="flex justify-between items-center mb-4">
                            <div className="flex items-center gap-4">
                                <h2 className="text-xl font-bold">絵本一覧</h2>
                                <label className="flex items-center space-x-2">
                                    <input
                                        type="checkbox"
                                        checked={includeDeletedBooks}
                                        onChange={(e) => setIncludeDeletedBooks(e.target.checked)}
                                        className="form-checkbox h-5 w-5 text-blue-600"
                                    />
                                    <span className="text-gray-700">削除済みユーザーの絵本も表示</span>
                                </label>
                            </div>
                        </div>
                        <div className="panel-content">
                            <BooksTable books={pictureBooks} onPrint={handlePrintButtonClick} />
                        </div>
                    </div>

                    {/* ログ（左下） */}
                    <div className="grid-panel">
                        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-4 gap-2">
                            <h2 className="text-lg sm:text-xl font-bold">システムログ</h2>
                            <div className="flex gap-2">
                                <button 
                                    onClick={copyLogsToClipboard}
                                    className={`action-button text-white font-bold py-2 px-4 sm:px-8 rounded text-sm sm:text-base ${
                                        copiedToClipboard 
                                            ? 'bg-green-500 hover:bg-green-700' 
                                            : 'bg-purple-500 hover:bg-purple-700'
                                    }`}
                                >
                                    {copiedToClipboard ? 'コピー済み!' : 'コピー'}
                                </button>
                                <button 
                                    onClick={async () => {
                                        await fetchLogs();
                                    }}
                                    className="action-button bg-green-500 hover:bg-green-700 text-white font-bold py-2 px-4 sm:px-8 rounded text-sm sm:text-base"
                                >
                                    更新
                                </button>
                            </div>
                        </div>
                        <div className="panel-content">
                            <div 
                                id="log-container"
                                className="bg-gray-900 text-gray-100 p-2 sm:p-4 rounded-lg font-mono text-xs sm:text-sm h-full overflow-auto select-text"
                                style={{ userSelect: 'text' }}
                            >
                                {isLoading ? (
                                    <div className="flex justify-center items-center h-full">
                                        <span>Loading...</span>
                                    </div>
                                ) : (
                                    logs.map((line, index) => (
                                        <div key={index} className="whitespace-pre-wrap break-words">
                                            {line}
                                        </div>
                                    ))
                                )}
                            </div>
                        </div>
                    </div>

                    {/* 設定情報（右下） */}
                    <div className="grid-panel">
                        <h2 className="text-lg sm:text-xl font-bold mb-4">システム設定</h2>
                        <div className="panel-content">
                            {settings ? (
                                <div className="space-y-4">
                                    <div className="p-3 sm:p-4 bg-gray-100 rounded-lg">
                                        <h3 className="font-bold text-base sm:text-lg mb-2">画像生成設定</h3>
                                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 items-center">
                                            <div className="text-gray-600 text-sm sm:text-base">使用ジェネレーター:</div>
                                            <div className="font-mono text-sm sm:text-base">{settings.imageGenerator}</div>
                                            <label htmlFor="admin-image-model" className="text-gray-600 text-sm sm:text-base">画像モデル:</label>
                                            <select
                                                id="admin-image-model"
                                                value={imageModelInput}
                                                onChange={e => setImageModelInput(e.target.value)}
                                                className="border rounded px-2 py-1 text-sm sm:text-base bg-white min-w-0"
                                            >
                                                {(settings.imageModelOptions ?? [imageModelInput]).map(model => (
                                                    <option key={model} value={model}>{model}</option>
                                                ))}
                                            </select>
                                            <div className="text-gray-600 text-sm sm:text-base">GPT-Image-2 Quality:</div>
                                            <select
                                                value={imageQualityInput}
                                                onChange={e => setImageQualityInput(e.target.value)}
                                                className="border rounded px-2 py-1 text-sm sm:text-base bg-white"
                                            >
                                                {(settings.imageQualityOptions ?? ['low', 'medium', 'high', 'auto']).map((quality) => (
                                                    <option key={quality} value={quality}>{quality}</option>
                                                ))}
                                            </select>
                                        </div>
                                    </div>
                                    <div className="p-3 sm:p-4 bg-gray-100 rounded-lg">
                                        <h3 className="font-bold text-base sm:text-lg mb-2">ChatGPT設定</h3>
                                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 items-center">
                                            <label htmlFor="admin-chat-model" className="text-gray-600 text-sm sm:text-base">使用モデル:</label>
                                            <select
                                                id="admin-chat-model"
                                                value={chatModelInput}
                                                onChange={e => setChatModelInput(e.target.value)}
                                                className="border rounded px-2 py-1 text-sm sm:text-base bg-white min-w-0"
                                            >
                                                {(settings.chatModelOptions ?? [chatModelInput]).map(model => (
                                                    <option key={model} value={model}>{model}</option>
                                                ))}
                                            </select>
                                            <div className="text-gray-600 text-sm sm:text-base">任意テキスト:</div>
                                            <textarea
                                                value={customTextInput}
                                                onChange={e => setCustomTextInput(e.target.value)}
                                                className="border rounded px-2 py-1 text-sm sm:text-base"
                                                rows={2}
                                            />
                                        </div>
                                        <div className="mt-3 flex items-center gap-3">
                                            <button
                                                type="button"
                                                onClick={saveSettings}
                                                disabled={isSavingSettings}
                                                className="px-4 py-2 rounded bg-blue-600 text-white disabled:bg-gray-400"
                                            >
                                                {isSavingSettings ? '保存中...' : '設定を保存'}
                                            </button>
                                            {settingsMessage && (
                                                <span className="text-sm text-gray-700">{settingsMessage}</span>
                                            )}
                                        </div>
                                    </div>
                                </div>
                            ) : (
                                <div className="flex justify-center items-center h-full">
                                    <span>Loading...</span>
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {/* モーダル */}
                {showModal && (
                    <div className="fixed z-10 inset-0 overflow-y-auto">
                        <div className="flex items-end justify-center min-h-screen-mobile pt-4 px-4 pb-20 text-center sm:block sm:p-0">
                            <div className="fixed inset-0 transition-opacity" aria-hidden="true">
                                <div className="absolute inset-0 bg-gray-500 opacity-75"></div>
                            </div>
                            <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg w-full mx-4 sm:mx-auto">
                                <div className="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
                                    <div>
                                        <h3 className="text-lg leading-6 font-medium text-gray-900">
                                            {editUser ? `編集: ${editUser.name}` : '新規ユーザー'}
                                        </h3>
                                        <div className="mt-2 space-y-3">
                                            <input 
                                                type="text" 
                                                value={newId} 
                                                onChange={e => setNewId(e.target.value)} 
                                                placeholder="Id" 
                                                className="border rounded w-full py-2 px-3 text-sm sm:text-base" 
                                            />
                                            <input 
                                                type="text" 
                                                value={newName} 
                                                onChange={e => setNewName(e.target.value)} 
                                                placeholder="Name" 
                                                className="border rounded w-full py-2 px-3 text-sm sm:text-base" 
                                            />
                                            <input 
                                                type="password" 
                                                value={newPassword} 
                                                onChange={e => setNewPassword(e.target.value)} 
                                                placeholder="Password" 
                                                className="border rounded w-full py-2 px-3 text-sm sm:text-base" 
                                            />
                                        </div>
                                    </div>
                                </div>
                                <div className="bg-gray-50 px-4 py-3 sm:px-6 flex flex-col sm:flex-row-reverse gap-3">
                                    <button 
                                        onClick={handleUpdate} 
                                        type="button" 
                                        className="w-full sm:w-auto inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-blue-600 text-base font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 sm:text-sm"
                                    >
                                        OK
                                    </button>
                                    <button 
                                        onClick={() => setShowModal(false)} 
                                        type="button" 
                                        className="w-full sm:w-auto inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 sm:text-sm"
                                    >
                                        キャンセル
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                )}

                {/* 印刷選択モーダル */}
                <PrintSelectionModal
                    isOpen={isPrintModalOpen}
                    onClose={() => setIsPrintModalOpen(false)}
                    onSelectPrint={executePrint}
                    bookKey={selectedBookForPrint ? selectedBookForPrint.key : 0}
                />
            </div>
        </>
    );
};

export default Admin;
