class LanguageService {
    async getLanguage(): Promise<'ja' | 'en'> {
        const res = await fetch('./api/language', { credentials: 'same-origin' });
        const data = await res.json();
        return data.language as 'ja' | 'en';
    }

    async setLanguage(lang: 'ja' | 'en'): Promise<void> {
        await fetch('./api/language', {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ language: lang })
        });
    }
}

const service = new LanguageService();
export default service;
