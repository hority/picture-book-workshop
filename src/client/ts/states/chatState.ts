import { atom, useRecoilCallback, useRecoilValue } from 'recoil';
import { ChatMessage } from '../types';
import { RecoilAtomKeys } from './recoilKeys';
import chatService from '../services/chatService';

export const defaultAssistantMessage: Record<'ja' | 'en', string> = {
    ja: 'こんにちは わたしは AIです。なんでも きいてください。',
    en: 'Hello! I am an AI. Ask me anything.'
};

const chatMessagesState = atom<ChatMessage[]>({
    key: RecoilAtomKeys.chatMessagesState,
    default: [{
        role: 'assistant',
        content: defaultAssistantMessage.ja,
    }],
});

export const chatMessagesActions = {
    useRefreshChatMessages: () =>
        useRecoilCallback(({ set }) => async (messages: ChatMessage[]) => {
            const newMessags = await chatService.post(messages);
            set(chatMessagesState, newMessags);
        }, []),
    useSetChatMessages: () =>
        useRecoilCallback(({ set }) => (messages: ChatMessage[]) => {
            set(chatMessagesState, messages);
        }, []),
};

export const chatMessagesSelectors = {
    useChatMessages: () => useRecoilValue(chatMessagesState),
};