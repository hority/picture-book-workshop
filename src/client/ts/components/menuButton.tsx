import React from 'react';

interface MenuButtonProps {
    isActive: boolean;
    onClick: () => void;
    children: React.ReactNode;
}

export const MenuButton = ({ isActive, onClick, children }: MenuButtonProps) => {
    return (
        <div 
            className={`mb-2 
            ${isActive ? "bg-white text-green-500" : "bg-green-500 hover:bg-green-700 text-white"}
            font-bold py-4 px-6 rounded transition duration-200 cursor-pointer`}
            onClick={onClick}
        >
            {isActive ? "> " : ""}
            {children}
        </div>
    );
};
