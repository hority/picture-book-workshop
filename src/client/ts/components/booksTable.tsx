import React from 'react';
import { PictureBook } from '../types';

interface Props {
    books: PictureBook[];
    onPrint: (book: PictureBook) => void;
}

const BooksTable: React.FC<Props> = ({ books, onPrint }) => {

    return (
        <table className="min-w-full divide-y divide-gray-200 mobile-table">
            <thead className="bg-gray-50">
                <tr>
                    <th className="px-2 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">ID</th>
                    <th className="px-2 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Title</th>
                    <th className="px-2 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Author</th>
                    <th className="px-2 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
                </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
                {books.map(book => (
                    <tr key={book.key}>
                        <td className="px-2 sm:px-6 py-4 whitespace-nowrap text-sm">{book.key}</td>
                        <td className="px-2 sm:px-6 py-4 whitespace-nowrap text-sm">{book.title}</td>
                        <td className="px-2 sm:px-6 py-4 whitespace-nowrap text-sm">{book.user?.name}</td>
                        <td className="px-2 sm:px-6 py-4 whitespace-nowrap">
                            <button
                                className="bg-blue-500 hover:bg-blue-700 text-white font-bold py-1 px-2 rounded text-xs"
                                onClick={() => onPrint(book)}
                            >
                                いんさつ
                            </button>
                        </td>
                    </tr>
                ))}
            </tbody>
        </table>
    );
};

export default BooksTable;

