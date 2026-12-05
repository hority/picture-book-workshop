import { Page, PictureBook } from '../types';

class PictureBookService {
    /**
     * ログインユーザーの作成した絵本一覧を取得する
     */
    async list(): Promise<PictureBook[]> {
        const response = await fetch('./api/picturebook', {
            method: 'GET',
            credentials: 'same-origin'
        });
        return await response.json();
    }

    async listAll(includeDeleted: boolean = false): Promise<PictureBook[]> {
        const response = await fetch(`./api/picturebook/all?include_deleted=${includeDeleted}`);
        return await response.json();
    }

    /**
     * ログインユーザーの絵のキーの一覧を取得する
     */
    async listImages(): Promise<string[]> {
        const response = await fetch('./api/image', {
            method: 'GET',
            credentials: 'same-origin'
        });
        return await response.json();
    }

    /**
     * 絵本1件の情報を取得する
     */
    async get(key: number): Promise<PictureBook> {
        const response = await fetch(`./api/picturebook/${key}`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        return await response.json();
    }

    /**
     * 絵本を作成する
     */
    async create(body: any): Promise<PictureBook> {
        const response = await fetch('./api/picturebook', {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(body)
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || `HTTP ${response.status}: ${response.statusText}`);
        }
        return result;
    }

    /**
     * 絵本を更新する
     */
    async update(key: number, body: any): Promise<PictureBook> {
        const response = await fetch(`./api/picturebook/${key}`, {
            method: 'PUT',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(body)
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || `HTTP ${response.status}: ${response.statusText}`);
        }
        return result;
    }

    /**
     * 絵本のページを更新する
     */
    async updatePage(key: number, body: any): Promise<Page> {
        const response = await fetch(`./api/page/${key}`, {
            method: 'PUT',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(body)
        });
        return await response.json();
    }

    /**
     * AIで1ページまたは絵本全体のおはなしを書き換える
     */
    async rewriteStory(
        pageKey: number,
        instruction: string,
        scope: 'page' | 'all'
    ): Promise<PictureBook> {
        const response = await fetch(`./api/page/${pageKey}/story/rewrite`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ instruction, scope })
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || `HTTP ${response.status}: ${response.statusText}`);
        }
        return result;
    }

    /**
     * ページを追加する
     */
    async createPage(bookKey: number, pageNumber: number, position: 'before' | 'after'): Promise<Page> {
        const response = await fetch(`./api/picturebook/${bookKey}/page`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ page_number: pageNumber, position })
        });
        return await response.json();
    }

    /**
     * ページを削除する
     */
    async deletePage(pageKey: number): Promise<void> {
        await fetch(`./api/page/${pageKey}`, {
            method: 'DELETE',
            credentials: 'same-origin'
        });
    }

    /**
     * 絵を作成する
     */
    async createImage(key: number, body: any): Promise<Page> {
        const response = await fetch(`./api/page/${key}/image`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(body)
        });
        return await response.json();
    }

    /**
     * 絵を作成する（新規作成または編集）
     */
    async createSingleImage(body: any, imageKey?: string): Promise<{key:string}> {
        if (imageKey) {
            // 既存の画像を編集
            const response = await fetch(`./api/image/${imageKey}/edit`, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(body)
            });
            
            const result = await response.json();
            
            // HTTPステータスエラーの場合
            if (!response.ok) {
                throw new Error(result.error || `HTTP ${response.status}: ${response.statusText}`);
            }
            
            return result;
        } else {
            // 新規作成
            const response = await fetch(`./api/image`, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(body)
            });
            return await response.json();
        }
    }

    /**
     * 絵を編集(inpaint)する
     */
    async editImage(key: string, body: any): Promise<{key:string}> {
        const response = await fetch(`./api/image/${key}/edit`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(body)
        });
        
        const result = await response.json();
        
        // HTTPステータスエラーの場合
        if (!response.ok) {
            throw new Error(result.error || `HTTP ${response.status}: ${response.statusText}`);
        }
        
        return result;
    }

    /**
     * ページのプロンプトヒントを生成する
     */
    async generatePromptHint(pageKey: number): Promise<{prompt: string}> {
        const response = await fetch(`./api/page/${pageKey}/hint`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const result = await response.json();
        
        // HTTPステータスエラーの場合
        if (!response.ok) {
            throw new Error(result.error || `HTTP ${response.status}: ${response.statusText}`);
        }
        
        return result;
    }

    /**
     * 画像をアップロードする
     */
    async uploadImage(file: File): Promise<{key: string}> {
        const formData = new FormData();
        formData.append('image', file);
        const response = await fetch('./api/image/upload', {
            method: 'POST',
            credentials: 'same-origin',
            body: formData
        });
        return await response.json();
    }

    /**
     * ページの音声を取得する
     */
    async getPageSpeech(pageKey: number): Promise<Blob> {
        const response = await fetch(`./api/page/${pageKey}/speech`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        if (!response.ok) {
            const result = await response.json();
            throw new Error(result.error || 'Failed to get speech');
        }
        return await response.blob();
    }

    async getPageVideo(pageKey: number): Promise<Blob> {
        const response = await fetch(`./api/page/${pageKey}/video`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        if (!response.ok) {
            const result = await response.json();
            throw new Error(result.error || 'Failed to get video');
        }
        return await response.blob();
    }

    async getPageVideoUrl(pageKey: number): Promise<{ url: string; player_url: string }> {
        const response = await fetch(`./api/page/${pageKey}/video_url`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || 'Failed to get video url');
        }
        return { url: result.url as string, player_url: result.player_url as string };
    }

    async getPageVideoLog(pageKey: number): Promise<string> {
        const response = await fetch(`./api/page/${pageKey}/video_log`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        if (!response.ok) {
            const result = await response.json();
            throw new Error(result.error || 'Failed to get video log');
        }
        return await response.text();
    }

    async startVideoJob(bookKey: number): Promise<{ job_id: string; status?: string; progress?: number; download_url?: string; player_url?: string }> {
        const response = await fetch(`./api/picturebook/${bookKey}/video`, {
            method: 'POST',
            credentials: 'same-origin'
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || 'Failed to start video job');
        }
        return result;
    }

    async getVideoJob(jobId: string): Promise<{ status: string; progress: number; message?: string; download_url?: string; player_url?: string }> {
        const response = await fetch(`./api/video_job/${jobId}`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || 'Failed to get job');
        }
        return result;
    }

    async listVideoCache(bookKey: number): Promise<{ key: number; page_number: string; exists: boolean }[]> {
        const response = await fetch(`./api/picturebook/${bookKey}/video_cache`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || 'Failed to list video cache');
        }
        return result;
    }

    async getFinalVideoStatus(bookKey: number): Promise<{ exists: boolean; url?: string; player_url?: string }> {
        const response = await fetch(`./api/picturebook/${bookKey}/final_video`, {
            method: 'GET',
            credentials: 'same-origin'
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || 'Failed to get video status');
        }
        return result;
    }

    async deleteFinalVideo(bookKey: number): Promise<void> {
        const response = await fetch(`./api/picturebook/${bookKey}/final_video`, {
            method: 'DELETE',
            credentials: 'same-origin'
        });
        if (!response.ok) {
            const result = await response.json();
            throw new Error(result.error || 'Failed to delete video');
        }
    }

    async deletePageVideo(pageKey: number): Promise<void> {
        const response = await fetch(`./api/page/${pageKey}/video_cache`, {
            method: 'DELETE',
            credentials: 'same-origin'
        });
        if (!response.ok) {
            const result = await response.json();
            throw new Error(result.error || 'Failed to delete video');
        }
    }
}

const service = new PictureBookService();
export default service;
