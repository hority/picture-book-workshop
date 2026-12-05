import React from 'react';
import styled from 'styled-components';
import { useT } from '../i18n';

const Loading = styled.div`
  border: 5px solid #f3f3f3;
  border-radius: 50%;
  border-top: 5px solid #3498db;
  width: 50px;
  height: 50px;
  animation: spin 2s linear infinite;
  @keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
  }
`

interface LoadingIndicatorProps {
    visible: boolean;
    message?: string;
    image?: string;
    showCancel?: boolean;
    onCancel?: () => void;
}

const LoadingIndicator = (props: LoadingIndicatorProps) => {
    const { visible, message, image, showCancel, onCancel } = props;
    const t = useT();

    return (
        <>
            {/* ローディングガード */}
            {visible && (
                <div className="fixed inset-0 flex items-center justify-center bg-black bg-opacity-50 z-[9999]">
                    <Loading className="bg-white p-8 rounded" />
                    <div className="absolute bottom-4 right-4 flex items-center space-x-2">
                        <img src={image ?? "./static/images/character_social_robot.svg"} alt="Cute character" width="50" height="50" />
                        <span className="text-white">{message ?? t('かんがえています　ちょっとまってね！')}</span>
                        {showCancel && (
                            <button
                                onClick={onCancel}
                                className="ml-4 bg-blue-500 hover:bg-blue-700 text-white px-3 py-1 rounded"
                            >
                                {t('やめる')}
                            </button>
                        )}
                    </div>
                </div>
            )}
        </>
    );
};

export default LoadingIndicator;