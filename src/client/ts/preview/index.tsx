import React from 'react';
import { createRoot, Root } from 'react-dom/client';
import { RecoilRoot } from 'recoil';
import languageState from '../states/languageState';
import ImmersivePreview from './ImmersivePreview';
import HorizontalPreview from './HorizontalPreview';
import { Page } from './types';

let root: Root | null = null;
let container: HTMLDivElement | null = null;

export function openPreview(pages: Page[], lang: 'ja' | 'en', mode: 'vertical' | 'horizontal' = 'vertical'): void {
  if (!container) {
    container = document.getElementById('preview-root') as HTMLDivElement;
    if (!container) {
      container = document.createElement('div');
      container.id = 'preview-root';
      document.body.appendChild(container);
    }
  }
  if (!root) {
    root = createRoot(container);
  }
  const handleClose = () => {
    root?.unmount();
    root = null;
  };
  root.render(
    <RecoilRoot initializeState={({ set }) => set(languageState, lang)}>
      {mode === 'horizontal' ? (
        <HorizontalPreview open={true} pages={pages} onClose={handleClose} />
      ) : (
        <ImmersivePreview open={true} pages={pages} onClose={handleClose} />
      )}
    </RecoilRoot>
  );
}
