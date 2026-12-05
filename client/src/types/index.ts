export type ViewMode = 'new' | 'picturebook';
export type Page = { key: number; book_key: number; page_number: string; story: string; prompt: string; image_url: string };
export type PictureBook = { key: number; title: string; hero: string; user_story: string; pages: Page[] };
