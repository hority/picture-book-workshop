import { ChatMessage } from '../types';

class ChatService {
    async post(messages: ChatMessage[]): Promise<ChatMessage[]> {
        const response = await fetch('./api/chat', {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({messages})
        });
        return await response.json();
    }
}

const service = new ChatService();
export default service;