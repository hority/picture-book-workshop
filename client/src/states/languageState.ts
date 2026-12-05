import { atom, useRecoilValue, useRecoilCallback } from 'recoil';
import { RecoilAtomKeys } from './recoilKeys';

const languageState = atom<'ja' | 'en'>({
    key: RecoilAtomKeys.languageState,
    default: 'ja',
});

export const languageActions = {
    useSetLanguage: () =>
        useRecoilCallback(({ set }) => (lang: 'ja' | 'en') => {
            set(languageState, lang);
        }, []),
};

export const languageSelectors = {
    useLanguage: () => useRecoilValue(languageState),
};

export default languageState;
