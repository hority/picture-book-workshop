import React, { useState } from 'react';
import { languageSelectors, languageActions } from '../states/languageState';
import languageService from '../services/languageService';
import { ConfirmModal } from './confirmModal';
import { chatMessagesSelectors, chatMessagesActions, defaultAssistantMessage } from '../states/chatState';

export const LanguageToggle = () => {
    const lang = languageSelectors.useLanguage();
    const setLanguage = languageActions.useSetLanguage();
    const chatMessages = chatMessagesSelectors.useChatMessages();
    const setChatMessages = chatMessagesActions.useSetChatMessages();
    const [target, setTarget] = useState<'ja' | 'en' | null>(null);
    const [visible, setVisible] = useState(false);

    const openModal = (tgt: 'ja' | 'en') => {
        if (tgt === lang) return;
        setTarget(tgt);
        setVisible(true);
    };

    const handleConfirm = async () => {
        if (!target) return;
        setLanguage(target);
        await languageService.setLanguage(target);
        if (chatMessages.length === 1) {
            setChatMessages([{ role: 'assistant', content: defaultAssistantMessage[target] }]);
        }
        setVisible(false);
        setTarget(null);
    };

    const handleCancel = () => {
        setVisible(false);
        setTarget(null);
    };

    const message =
        target === 'en'
            ? 'えいごに　きりかえますか？ / Switch to English?'
            : 'にほんごに　きりかえますか？ / Switch to Japanese?';

    return (
        <>
            <button
                className="mt-2 w-full bg-blue-500 hover:bg-blue-700 text-white font-bold py-4 px-6 rounded transition duration-200 flex items-center justify-between text-sm"
                onClick={() => openModal(lang === 'ja' ? 'en' : 'ja')}
            >
                <span>げんご / Language</span>
                <span className="flex space-x-2">
                    <span className={`w-6 h-6 flex items-center justify-center rounded-full border-2 ${lang === 'ja' ? 'opacity-100' : 'opacity-40'}`}>🇯🇵</span>
                    <span className={`w-6 h-6 flex items-center justify-center rounded-full border-2 ${lang === 'en' ? 'opacity-100' : 'opacity-40'}`}>🇺🇸</span>
                </span>
            </button>
            <ConfirmModal
                visible={visible}
                message={message}
                onConfirm={handleConfirm}
                onCancel={handleCancel}
            />
        </>
    );
};

export default LanguageToggle;
