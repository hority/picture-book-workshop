import { atom, selector, useRecoilCallback, useRecoilValue } from 'recoil';
import { PictureBook } from '../types';
import { RecoilAtomKeys, RecoilSelectorKeys } from './recoilKeys';
import pictureBookService from '../services/pictureBookService';

// 情報保持のためのState
const pictureBooksState = atom<PictureBook[]>({
    key: RecoilAtomKeys.pictureBooksState,
    default: [],
});

const selectedPictureBookKeyState = atom<number | undefined>({
    key: RecoilAtomKeys.selectedPictureBookKeyState,
    default: undefined,
});

const imageKeysStage = atom<string[]>({
    key: RecoilAtomKeys.imageKeysState,
    default: [],
});

// 情報取得のためのSelector(操作を限定したいので直接exportしない)
// 絵本の一覧
const pictureBooksSelector = selector<PictureBook[]>({
    key: RecoilSelectorKeys.pictureBooksSelector,
    get: ({ get }) => get(pictureBooksState),
});


const selectedPictureBookSelector = selector<PictureBook | undefined>({
    key: RecoilSelectorKeys.selectedPictureBookSelector,
    get: ({ get }) => {
        const key = get(selectedPictureBookKeyState);
        const books = get(pictureBooksState);
        return books.find((book) => book.key === key);
    },
});

const imageKeysSelector = selector<string[]>({
    key: RecoilSelectorKeys.imageKeysSelector,
    get: ({ get }) => get(imageKeysStage),
});

// State更新のためのAction(公開用hooks)
export const pictureBooksActions = {
    useRefreshPictureBooks: () =>
        useRecoilCallback(({ set }) => async () => {
            const books = await pictureBookService.list();
            set(pictureBooksState, books);
        },[]),

    useSetSelectedPictureBookKey: () =>
        useRecoilCallback(({ set }) => (key: number | undefined) => {
            set(selectedPictureBookKeyState, key);
        },[]),

    useRefreshImageKeys: () =>
        useRecoilCallback(({ set }) => async () => {
            const keys = await pictureBookService.listImages();
            set(imageKeysStage, keys);
        },[]),
}

// State取得のためのSelector(公開用hooks)
export const pictureBooksSelectors = {
    usePictureBooks: () =>
        useRecoilValue(pictureBooksSelector),

    useSelectedPictureBookKey: () =>
        useRecoilValue(selectedPictureBookKeyState),

    useSelectedPictureBook: () =>
        useRecoilValue(selectedPictureBookSelector),

    useImageKeys: () =>
        useRecoilValue(imageKeysSelector),
}

