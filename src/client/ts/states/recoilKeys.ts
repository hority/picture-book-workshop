export const RecoilAtomKeys = {
    pictureBooksState: 'pictureBooksState',
    selectedPictureBookKeyState: 'selectedPictureBookKeyState',
    imageKeysState: 'imageKeysState',
    userState: 'userState',
    viewModeState: 'viewModeState',
    chatMessagesState: 'chatMessagesState',
    sidebarVisibleState: 'sidebarVisibleState',
    adminViewModeState: 'adminViewModeState',
    loadingState: 'loadingState',
    currentPageIndexState: 'currentPageIndexState',
    languageState: 'languageState',
} as const;

export const RecoilSelectorKeys = {
    currentUser: 'currentUser',
    pictureBooksSelector: 'pictureBooksSelector',
    selectedPictureBookSelector: 'selectedPictureBookSelector',
    imageKeysSelector: 'imageKeysSelector',
} as const;