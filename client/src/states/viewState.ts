import { atom, useRecoilCallback, useRecoilValue } from 'recoil';
import { ViewMode } from '../types';
import { RecoilAtomKeys } from './recoilKeys';

const viewModeState = atom<ViewMode>({
    key: RecoilAtomKeys.viewModeState,
    default: 'new',
});

const sidebarVisibleState = atom<boolean>({
    key: RecoilAtomKeys.sidebarVisibleState,
    default: false, // Start with sidebar hidden on mobile by default
});

const loadingState = atom<boolean>({
    key: RecoilAtomKeys.loadingState,
    default: false,
});

const currentPageIndexState = atom<number>({
    key: RecoilAtomKeys.currentPageIndexState,
    default: 0,
});

export const viewStateActions = {
    useSetViewMode: () =>
        useRecoilCallback(({ set }) => (mode: ViewMode) => {
            set(viewModeState, mode);
        },[]),
    useToggleSidebar: () =>
        useRecoilCallback(({ set, snapshot }) => async () => {
            const currentVisible = await snapshot.getPromise(sidebarVisibleState);
            set(sidebarVisibleState, !currentVisible);
        },[]),
    useSetSidebarVisible: () =>
        useRecoilCallback(({ set }) => (visible: boolean) => {
            set(sidebarVisibleState, visible);
        },[]),
    useSetLoading: () =>
        useRecoilCallback(({ set }) => (isLoading: boolean) => {
            set(loadingState, isLoading);
        },[]),
    useSetCurrentPageIndex: () =>
        useRecoilCallback(({ set }) => (pageIndex: number) => {
            set(currentPageIndexState, pageIndex);
        },[]),
}

// State取得のためのSelector(公開用hooks)
export const viewStateSelectors = {
    useViewMode: () =>
        useRecoilValue(viewModeState),
    useSidebarVisible: () =>
        useRecoilValue(sidebarVisibleState),
    useLoading: () =>
        useRecoilValue(loadingState),
    useCurrentPageIndex: () =>
        useRecoilValue(currentPageIndexState),
}
