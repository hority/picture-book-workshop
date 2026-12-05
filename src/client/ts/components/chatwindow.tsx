import React, { useEffect } from 'react';
import { chatMessagesSelectors } from '../states/chatState';

const ChatWindow = () => {
  const chatMessages = chatMessagesSelectors.useChatMessages();
  const scrollRef = React.useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTo(0, scrollRef.current.scrollHeight);
    }
  }, [chatMessages]);

  return (
    <>
      <div className="relative h-full flex flex-col" style={{ backgroundColor: 'lightblue' }}>
        <div className="flex-1 min-h-0 p-2 sm:p-4 flex flex-col space-y-4 overflow-y-auto"
          ref={scrollRef}
        >
          {chatMessages.map((message, i) => (
            <div key={i} className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'} w-full`}>
              {message.role !== 'user' && (
                <div className="flex-shrink-0 mr-2 mt-1">
                  <img 
                    src="/static/images/character_social_robot.svg" 
                    alt="Bot Avatar" 
                    className="w-8 h-8 rounded-full object-cover"
                  />
                </div>
              )}
              <div className={`rounded-lg px-3 py-2 sm:px-4 sm:py-2 text-base sm:text-lg w-fit ${message.role === 'user' ? 'bg-green-400' : 'bg-white'}`}
                style={{ maxWidth: '85%' }}
              >
                {message.content}
              </div>
            </div>
          ))}
        </div>
      </div>
    </>
  );
};

export default ChatWindow;
