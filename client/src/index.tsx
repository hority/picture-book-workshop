import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';
import { RecoilRoot } from 'recoil';
import NewBookForm from './components/newbookform';
import { StoryEditor } from './components/storyEditor';
import { TitleEditModal } from './components/titleEditModal';
import { ImageGenerationModal } from './components/imageGenerationModal';
import { pictureBooksSelectors } from './states/pictureBooksState';
import { viewStateActions, viewStateSelectors } from './states/viewState';
import service from './services/pictureBookService';

function Workshop() {
  const book = pictureBooksSelectors.useSelectedPictureBook();
  const isLoading = viewStateSelectors.useLoading();
  const setIsLoading = viewStateActions.useSetLoading();
  const [titleOpen, setTitleOpen] = useState(false);
  const [picturePage, setPicturePage] = useState<number|null>(null);
  const [storyPage, setStoryPage] = useState<number|null>(null);
  const [orientation, setOrientation] = useState('portrait');
  const [notice, setNotice] = useState('');

  async function savePdf() {
    setNotice('PDF を つくっています…');
    setIsLoading(true);
    try {
      const url = URL.createObjectURL(await service.pdf(orientation));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'picture-book.pdf';
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 15000);
      setNotice('PDF を ダウンロードしました。');
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'PDF を つくれませんでした。');
    } finally {
      setIsLoading(false);
    }
  }

  return <>
    <section aria-labelledby="create-label">
      <h2 id="create-label">おはなしの たね</h2>
      <fieldset disabled={isLoading}><NewBookForm /></fieldset>
    </section>
    {book && <section aria-labelledby="book-heading">
      <div className="actions">
        <h2 id="book-heading">{book.title}</h2>
        <button type="button" onClick={() => setTitleOpen(true)}>タイトルを かえる</button>
      </div>
      <div id="pages">
        {book.pages.map((page,index) => <section className="page" key={page.key}>
          <h3>{index ? `${index} ページ` : 'ひょうし'}</h3>
          {page.image_url && <img src={`data:image/png;base64,${page.image_url}`} alt={`${index ? index+' ページ' : 'ひょうし'}の 絵`}/>}
          {index !== 0 && <StoryEditor page={page} editingStoryPageKey={storyPage}
            setEditingStoryPageKey={setStoryPage} compactMode />}
          <button type="button" disabled={isLoading} onClick={() => setPicturePage(page.key)}>絵を つくる</button>
        </section>)}
      </div>
      <div className="actions">
        <label>PDF の むき <select value={orientation} onChange={event => setOrientation(event.target.value)}>
           <option value="portrait">A4 たて</option><option value="landscape">A4 よこ</option></select></label>
        <button type="button" disabled={isLoading || storyPage !== null} onClick={savePdf}>PDF を つくる</button>
      </div>
      <TitleEditModal visible={titleOpen} currentTitle={book.title} bookKey={book.key}
        setIsLoading={setIsLoading} onClose={() => setTitleOpen(false)}/>
      <ImageGenerationModal visible={picturePage !== null} pageKey={picturePage}
        setIsLoading={setIsLoading} onClose={() => setPicturePage(null)}/>
    </section>}
    <p id="status" role="status">{notice || (isLoading ? 'しょり中…' : '')}</p>
  </>;
}

const root = document.getElementById('react-editor');
if (root) createRoot(root).render(<RecoilRoot><Workshop /></RecoilRoot>);
