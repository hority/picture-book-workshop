interface ImageStyle {
    id: number;
    name: string;
    prompt_addition: string;
    image_url?: string;
    is_active: boolean;
    sort_order: number;
    created_at?: string;
    updated_at?: string;
}

class ImageStyleService {
    // Get active styles for users
    async getActiveStyles(): Promise<ImageStyle[]> {
        const response = await fetch('/api/image-styles');
        if (!response.ok) {
            throw new Error('Failed to fetch image styles');
        }
        return response.json();
    }

    // Admin methods
    async getAllStyles(): Promise<ImageStyle[]> {
        const response = await fetch('/api/admin/image-styles');
        if (!response.ok) {
            throw new Error('Failed to fetch image styles');
        }
        return response.json();
    }

    async createStyle(style: Partial<ImageStyle>): Promise<ImageStyle> {
        const response = await fetch('/api/admin/image-styles', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(style),
        });
        if (!response.ok) {
            throw new Error('Failed to create image style');
        }
        return response.json();
    }

    async updateStyle(id: number, style: Partial<ImageStyle>): Promise<ImageStyle> {
        const response = await fetch(`/api/admin/image-styles/${id}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(style),
        });
        if (!response.ok) {
            throw new Error('Failed to update image style');
        }
        return response.json();
    }

    async deleteStyle(id: number): Promise<void> {
        const response = await fetch(`/api/admin/image-styles/${id}`, {
            method: 'DELETE',
        });
        if (!response.ok) {
            throw new Error('Failed to delete image style');
        }
    }
}

export const imageStyleService = new ImageStyleService();
export type { ImageStyle };
