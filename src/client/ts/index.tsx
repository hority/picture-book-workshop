import React from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app';
import '../css/main.css';
const container = document.getElementById('contents');
const root = createRoot(container!);
root.render(
    <App />
);