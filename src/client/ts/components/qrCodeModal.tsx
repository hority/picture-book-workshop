import React, { useEffect, useState } from 'react';
import { useT } from '../i18n';

interface QRCodeModalProps {
    isOpen: boolean;
    onClose: () => void;
    bookKey: number;
}

export const QRCodeModal = ({ isOpen, onClose, bookKey }: QRCodeModalProps) => {
    const [selectedOrientation, setSelectedOrientation] = useState<'portrait' | 'landscape'>('portrait');
    const t = useT();
    const [links, setLinks] = useState<{ bookKey: number; portrait: string; landscape: string } | null>(null);
    const [error, setError] = useState(false);

    useEffect(() => {
        setLinks(null);
        setError(false);
        if (!isOpen) return;
        const controller = new AbortController();
        fetch(`./api/picturebook/${bookKey}/share`, {
            credentials: 'same-origin',
            cache: 'no-store',
            signal: controller.signal,
        })
            .then(response => {
                if (!response.ok) throw new Error('Could not create PDF share link');
                return response.json();
            })
            .then(data => {
                if (typeof data.portrait !== 'string' || typeof data.landscape !== 'string') {
                    throw new Error('Invalid PDF share links');
                }
                if (!controller.signal.aborted) setLinks({ bookKey, ...data });
            })
            .catch(() => {
                if (!controller.signal.aborted) setError(true);
            });
        return () => controller.abort();
    }, [isOpen, bookKey]);

    if (!isOpen) return null;
    const currentUrl = links?.bookKey === bookKey ? links[selectedOrientation] : null;
    // Generate QR images on our own origin: the URL contains a bearer token.
    const qrCodeUrl = currentUrl
        ? `./api/qrcode?size=200x200&data=${encodeURIComponent(currentUrl)}`
        : null;

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-2 sm:p-4" style={{ margin: '0px' }}>
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-md sm:max-w-lg max-h-[95vh] overflow-y-auto transform transition-all">
                <div className="bg-gray-50 px-4 py-2 sm:px-8 sm:py-6 rounded-t-xl border-b flex justify-between items-center">
                    <h3 className="text-lg sm:text-xl font-bold text-gray-800">{t('QRコード')}</h3>
                    <button 
                        onClick={onClose}
                        className="bg-gray-200 hover:bg-gray-300 rounded-full p-2 sm:p-3 transition duration-200 focus:outline-none"
                    >
                        <svg className="w-4 h-4 sm:w-6 sm:h-6 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                <div className="px-4 py-4 sm:px-12 sm:py-12">
                    {/* Orientation Selection */}
                    <div className="mb-4 sm:mb-8">
                        <h4 className="text-base sm:text-lg font-bold text-gray-800 mb-4 text-center">{t('いんさつの　むきを　えらんで　ください')}</h4>
                        <div className="flex justify-center space-x-4">
                            <button
                                onClick={() => setSelectedOrientation('portrait')}
                                className={`flex flex-col items-center space-y-2 p-3 rounded-lg border-2 transition duration-200 ${
                                    selectedOrientation === 'portrait' 
                                        ? 'border-blue-500 bg-blue-50' 
                                        : 'border-gray-300 hover:border-blue-300'
                                }`}
                            >
                                <svg className="w-8 h-10 text-blue-600" fill="currentColor" viewBox="0 0 100 120">
                                    <rect x="10" y="10" width="80" height="100" fill="white" stroke="currentColor" strokeWidth="2" rx="2"/>
                                    <rect x="20" y="20" width="60" height="35" fill="#e5f3ff" stroke="currentColor" strokeWidth="1" rx="1"/>
                                    <line x1="20" y1="65" x2="80" y2="65" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                    <line x1="20" y1="72" x2="75" y2="72" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                    <line x1="20" y1="79" x2="80" y2="79" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                </svg>
                                <span className="text-sm font-bold text-gray-700">{t('たて')}</span>
                            </button>
                            
                            <button
                                onClick={() => setSelectedOrientation('landscape')}
                                className={`flex flex-col items-center space-y-2 p-3 rounded-lg border-2 transition duration-200 ${
                                    selectedOrientation === 'landscape' 
                                        ? 'border-green-500 bg-green-50' 
                                        : 'border-gray-300 hover:border-green-300'
                                }`}
                            >
                                <svg className="w-10 h-8 text-green-600" fill="currentColor" viewBox="0 0 120 100">
                                    <rect x="10" y="10" width="100" height="80" fill="white" stroke="currentColor" strokeWidth="2" rx="2"/>
                                    <rect x="20" y="20" width="40" height="60" fill="#e8f5e8" stroke="currentColor" strokeWidth="1" rx="1"/>
                                    <line x1="70" y1="30" x2="95" y2="30" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                    <line x1="70" y1="37" x2="90" y2="37" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                    <line x1="70" y1="44" x2="95" y2="44" stroke="currentColor" strokeWidth="1.5" opacity="0.6"/>
                                </svg>
                                <span className="text-sm font-bold text-gray-700">{t('よこ')}</span>
                            </button>
                        </div>
                    </div>
                    
                    <div className="flex flex-col items-center space-y-4 sm:space-y-10">
                        <div className="bg-gray-50 p-4 sm:p-8 rounded-lg shadow-md">
                            {qrCodeUrl ? (
                                <img
                                    src={qrCodeUrl}
                                    alt="QR Code"
                                    referrerPolicy="no-referrer"
                                    className="w-48 h-48 sm:w-64 sm:h-64"
                                />
                            ) : (
                                <p role={error ? 'alert' : 'status'}>
                                    {error
                                        ? t('QRコードを つくれませんでした。とじて もういちど おためしください。')
                                        : t('QRコードを つくっています…')}
                                </p>
                            )}
                        </div>
                        <p className="text-sm text-center text-gray-600">{t('このQRコードは 7日間 つかえます。たいせつに ほかんしてね。')}</p>
                        <p className="text-base sm:text-xl text-center text-gray-700 leading-relaxed">
                            {t('スマートフォンで QRコードを よみとると\nPDFを みることが できます').split('\n').map((line, i) => (
                                <React.Fragment key={i}>
                                    {line}
                                    {i === 0 && <br />}
                                </React.Fragment>
                            ))}
                        </p>
                    </div>
                </div>
                <div className="bg-gray-50 px-4 py-3 sm:px-8 sm:py-8 rounded-b-xl border-t">
                    <button
                        onClick={onClose}
                        className="w-full bg-blue-500 hover:bg-blue-700 text-white font-bold py-3 px-4 sm:py-4 sm:px-8 rounded-lg transition duration-200 text-base sm:text-lg"
                    >
                        {t('とじる')}
                    </button>
                </div>
            </div>
        </div>
    );
};
