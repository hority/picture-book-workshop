import React, { Suspense } from 'react';
import { RecoilRoot } from 'recoil';
import { RouterProvider, createBrowserRouter, useParams } from 'react-router-dom';
import { Sidebar } from './components/sidebar';
import { MainWindow } from './components/mainwindow';
import { AdminSwitcher } from './adminSwitcher';

const Root = () => {
    return (
        <RecoilRoot>
            <Suspense fallback={<div>Loading...</div>}>
                <AdminSwitcher />
            </Suspense>
        </RecoilRoot>
    );
}

const base = (window as any).url_prefix || "/";

const router = createBrowserRouter([{
    path: "/:view?",
    element: <Root />,
}], {
    basename: base
});

export const App = () => {
    return <RouterProvider router={router} />
};
