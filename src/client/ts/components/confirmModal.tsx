import React from 'react';
import { createPortal } from 'react-dom';
import { useT } from '../i18n';

interface ConfirmModalProps {
    visible: boolean;
    message: string;
    onConfirm: () => void;
    onCancel: () => void;
}

export const ConfirmModal = ({ visible, message, onConfirm, onCancel }: ConfirmModalProps) => {
    const t = useT();
    if (!visible) return null;
    return createPortal(
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-[9999] p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-sm transform transition-all">
                <div className="px-6 py-8 text-center">
                    <p className="mb-6 text-sm">{message}</p>
                    <div className="flex justify-center space-x-4">
                        <button
                            onClick={onConfirm}
                            className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded text-sm"
                        >
                            {t('はい')}
                        </button>
                        <button
                            onClick={onCancel}
                            className="bg-gray-500 hover:bg-gray-700 text-white font-bold py-2 px-4 rounded text-sm"
                        >
                            {t('いいえ')}
                        </button>
                    </div>
                </div>
            </div>
        </div>,
        document.body
    );
};

export default ConfirmModal;
