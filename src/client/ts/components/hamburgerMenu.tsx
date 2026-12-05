import React from 'react';
import { useT } from '../i18n';

interface HamburgerMenuProps {
    onClick: () => void;
    className?: string;
}

export const HamburgerMenu: React.FC<HamburgerMenuProps> = ({ onClick, className = '' }) => {
    const t = useT();
    return (
        <button
            onClick={onClick}
            className={`p-2 rounded-md hover:bg-gray-200 focus:outline-none focus:ring-2 focus:ring-blue-500 ${className}`}
            aria-label={t('メニューを開く')}
        >
            <svg
                className="h-6 w-6"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
            >
                <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M4 6h16M4 12h16M4 18h16"
                />
            </svg>
        </button>
    );
};