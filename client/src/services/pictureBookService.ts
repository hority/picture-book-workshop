// Portfolio adapter: no accounts, persistence, upload, or workshop access.
import type { Page, PictureBook } from '../types';

let book: PictureBook | undefined;
let sequence = 0;
const clone = () => book ? structuredClone(book) : undefined;

async function post(path: string, body: unknown) {
  const response = await fetch(path, {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  });
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error ?? 'やりなおしてください。');
  return response;
}
function pageByKey(key: number) {
  const page = book?.pages.find(page => page.key === key);
  if (!page) throw new Error('ページが みつかりません。');
  return page;
}

const service = {
  async list() { const value = clone(); return value ? [value] : []; },
  async listImages() { return []; },
  async create(input: {title: string; hero: string; user_story: string}) {
    const data = await (await post('/api/story', {title:input.title, hero:input.hero, idea:input.user_story})).json();
    const key = ++sequence;
    book = { ...input, key, title:data.title, pages:['', ...data.pages].map((story, i) => ({
      key: ++sequence, book_key:key, page_number:String(i), story, prompt:'', image_url:''
    })) };
    return structuredClone(book);
  },
  async update(key: number, changes: {title: string}) {
    if (!book || book.key !== key) throw new Error('えほんが みつかりません。');
    book.title = changes.title.trim().slice(0, 60);
  },
  async updatePage(key: number, changes: Partial<Pick<Page, 'story' | 'prompt'>>) {
    const page = pageByKey(key);
    if (changes.story !== undefined) page.story = changes.story.trim().slice(0,180);
    if (changes.prompt !== undefined) page.prompt = changes.prompt.trim().slice(0,180);
  },
  async createImage(key: number, changes: {prompt: string}) {
    const page = pageByKey(key);
    const data = await (await post('/api/illustration', {page:Number(page.page_number),text:changes.prompt})).json();
    page.image_url = data.png;
  },
  async pdf(orientation: string) {
    const current = clone();
    if (!current) throw new Error('まず えほんを つくってください。');
    const response = await post('/api/pdf',{title:current.title,pages:current.pages.slice(1).map(page => page.story),
      images:current.pages.map(page => page.image_url || null),orientation});
    return response.blob();
  }
};
export default service;
