import { atom, selector, useRecoilCallback, useRecoilValue } from 'recoil';
import { User } from '../types';
import userService from '../services/userService';
import { RecoilAtomKeys, RecoilSelectorKeys } from './recoilKeys';

const userState = atom<User | undefined>({
    key: RecoilAtomKeys.userState,
    default: undefined,
});

// 情報取得のためのSelector(操作を限定したいので直接exportしない)
// ログイン中ユーザー取得要のselector
const currentUserSelector = selector<User | undefined>({
    key: RecoilSelectorKeys.currentUser,
    get: ({ get }) => get(userState),
});

// State更新のためのAction(公開用hooks)
export const currentUserActions = {
    useRefreshCurrentUser: () =>
        useRecoilCallback(({ set }) => async () => {
            const user = await userService.getCurrentUser();
            set(userState, user);
        },[]),
}

// State取得のためのSelector(公開用hooks)
export const loginInfoSelectors = {
    useCurrentUser: () =>
        useRecoilValue(currentUserSelector),
}
