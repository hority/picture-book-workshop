import React, { useState } from 'react';
import pictureBookService from '../services/pictureBookService';
import { pictureBooksActions } from '../states/pictureBooksState';
import { viewStateActions } from '../states/viewState';
import { useT } from '../i18n';

const NewBookForm = () => {
  const [title, setTitle] = useState('');
  const [hero, setHero] = useState('');
  const [summary, setSummary] = useState('');
  const [error, setError] = useState('');
  const setIsLoading = viewStateActions.useSetLoading();

  const refreshPictureBooks = pictureBooksActions.useRefreshPictureBooks();
  const setSelectedBookKey = pictureBooksActions.useSetSelectedPictureBookKey();
  const setCurrentPageIndex = viewStateActions.useSetCurrentPageIndex();
  const setViewMode = viewStateActions.useSetViewMode();
  const t = useT();

  const handleSubmit = async(e:any) => {
    e.preventDefault();
    if (!title || !hero) {
      return;
    }
    setError('');
    setIsLoading(true);
    try{
      const newBook = await pictureBookService.create({ title, hero, user_story: summary });
      await refreshPictureBooks();
      setSelectedBookKey(newBook.key);
      // Reset page index when creating a new book
      setCurrentPageIndex(0);
      // Navigate to the editing screen for the new book
      setViewMode('picturebook');
    } catch (error) {
      console.error('Failed to create picture book:', error);
      setError(t('おはなしを　つくれませんでした。もういちど　ためして　ください。'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className='p-4 sm:p-6 flex-1 flex flex-col space-y-4 bg-white rounded-lg shadow-md'>
      <form onSubmit={handleSubmit} className="space-y-4 text-lg">
        {error && <p role="alert" className="text-red-700">{error}</p>}
        <div>
          <label htmlFor="title" className="block text-lg font-medium text-gray-600">{t('えほん の だいめい')}</label>
          <input
            id="title"
            name="title"
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="mt-1 p-2 w-full border rounded-md text-xl"
          />
        </div>
        <div>
          <label htmlFor="hero" className="block text-lg font-medium text-gray-600">{t('ものがたりの しゅじんこう')}</label>
          <textarea
            id="hero"
            name="hero"
            value={hero}
            onChange={(e) => setHero(e.target.value)}
            className="mt-1 p-2 w-full border rounded-md text-xl"
            rows={3}
            required
          />
        </div>
        <div>
          <label htmlFor="summary" className="block text-lg font-medium text-gray-600">{t('どんな おはなし？')}</label>
          <textarea
            id="summary"
            name="summary"
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            className="mt-1 p-2 w-full border rounded-md text-xl"
            rows={5}
          />
        </div>
        <button type="submit" 
          className={`bg-orange-500 hover:bg-orange-700 text-white font-bold py-4 px-6 rounded transition duration-200 cursor-pointer `}>
          {t('えほん を つくる！')}
        </button>
      </form>
    </div>
  );
};

export default NewBookForm;
