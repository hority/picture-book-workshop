import React, { useEffect, useRef, useState } from 'react'
import userService from '../services/userService';
import { currentUserActions, loginInfoSelectors } from '../states/userState';
import { useT } from '../i18n';
interface UpdateNameModalProps {
    visible: boolean;
    onClose: () => void;
}
export const UpdateNameModal = (props: UpdateNameModalProps) => {
    const currentUser = loginInfoSelectors.useCurrentUser();
    const refreshCurrentUser = currentUserActions.useRefreshCurrentUser();
    const { visible, onClose } = props;
    const [newName, setNewName] = useState("");
    const userNameRef = useRef<HTMLInputElement>(null);
    const userName = currentUser?.name ?? "";
    const t = useT();

    useEffect(() => {
        // focus
        if (visible) {
            setNewName(userName);
            userNameRef.current?.focus();
        }
    }, [visible, userName]);

    const handleUpdate = async () => {
        if(!newName.trim()) {
            return;
        }
        // API call to update user name
        // After successful update, refresh the current user
        await userService.update(currentUser!.key, {
            name: newName.trim(),
        });
        await refreshCurrentUser();
        onClose();
    }

    const handleCancel = () => {
        setNewName(userName);
        onClose();
    }

    if (!visible) {
        return null;
    }

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-[9999] p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-md transform transition-all">
                {/* Header */}
                <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:py-4 rounded-t-xl border-b flex justify-between items-center">
                    <h3 className="text-lg sm:text-xl font-bold text-gray-800">
                        {t('おなまえをおしえてね')}
                    </h3>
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
                <div className="px-4 py-6 sm:px-6 sm:py-8">
                    <div className="mt-2">
                        <input
                            ref={userNameRef}
                            type="text"
                            value={newName}
                            onChange={e => setNewName(e.target.value)}
                            placeholder={t('なまえ')}
                            className="w-full border rounded-lg py-3 px-4 text-black font-bold text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent no-touch-callout"
                        />
                    </div>
                </div>
                
                {/* Footer */}
                <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:py-4 rounded-b-xl border-t flex space-x-2">
                    <button 
                        onClick={handleUpdate} 
                        disabled={!newName.trim()}
                        className="flex-1 bg-blue-500 hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white font-bold py-3 px-4 rounded-lg transition duration-200"
                    >
                        OK
                    </button>
                    <button
                        onClick={handleCancel}
                        className="flex-1 bg-gray-500 hover:bg-gray-700 text-white font-bold py-3 px-4 rounded-lg transition duration-200"
                    >
                        {t('やめる')}
                    </button>
                </div>
            </div>
        </div>
    )
}