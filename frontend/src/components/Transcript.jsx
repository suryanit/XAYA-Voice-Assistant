/**
 * Transcript Component
 * Renders the conversation history between the user and Xaya.
 * Supports auto-scrolling and displays a "Thinking" indicator when the AI is processing.
 */
import { useEffect, useRef } from 'react';

const Transcript = ({ lines = [], isThinking }) => {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [lines, isThinking]);

  return (
    <div className="flex-1 overflow-y-auto pr-4 space-y-6 text-left custom-scrollbar p-8 bg-white/5 backdrop-blur-inner">
      {lines.length === 0 ? (
        <div className="h-full flex flex-col items-center justify-center text-slate-400 opacity-60 animate-fade-in">
          <div className="p-8 bg-white/50 rounded-[40px] mb-6 shadow-sm">
             <span className="text-5xl">✨</span>
          </div>
          <p className="font-bold text-xl tracking-tight">How can Xaya help you today?</p>
          <p className="text-sm mt-2">Try asking about your recent orders.</p>
        </div>
      ) : (
        <>
          {lines.map((line, idx) => {
            const isObject = typeof line === 'object';
            const role = isObject ? line.role : 'assistant';
            const text = isObject ? line.text : line;
            const isUser = role === 'user';

            return (
              <div key={idx} className={`flex flex-col animate-fade-in ${isUser ? 'items-end' : 'items-start'}`}>
                <div className={`flex items-start gap-4 max-w-[90%] ${isUser ? 'flex-row-reverse' : ''}`}>
                  <div className={`w-10 h-10 rounded-2xl flex items-center justify-center flex-shrink-0 mt-1 shadow-md ${
                    isUser ? 'bg-gradient-to-br from-blue-500 to-indigo-600' : 'bg-white'
                  }`}>
                    <span className={`font-black text-[10px] ${isUser ? 'text-white' : 'text-blue-600'}`}>
                      {isUser ? 'ME' : 'XA'}
                    </span>
                  </div>
                  <div className={`py-4 px-6 rounded-[28px] shadow-sm ${
                    isUser 
                      ? 'rounded-tr-none bg-gradient-to-br from-blue-600 to-indigo-700 text-white shadow-[0_8px_16px_-4px_rgba(37,99,235,0.3)]' 
                      : 'rounded-tl-none bg-white text-slate-800 border border-slate-100'
                  }`}>
                    <p className="leading-relaxed text-[16px] font-medium">{text}</p>
                  </div>
                </div>
              </div>
            );
          })}
          
          {isThinking && (
            <div className="flex items-start gap-4 animate-fade-in">
              <div className="w-10 h-10 rounded-2xl bg-white flex items-center justify-center flex-shrink-0 mt-1 shadow-sm border border-slate-50">
                <span className="font-black text-[10px] text-blue-400 animate-pulse">XA</span>
              </div>
              <div className="py-4 px-6 rounded-[28px] rounded-tl-none bg-white/50 border border-white/40 flex gap-2 items-center backdrop-blur-sm">
                <span className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></span>
                <span className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></span>
                <span className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></span>
              </div>
            </div>
          )}
        </>
      )}
      <div ref={endRef} />
    </div>
  );
};

export default Transcript;
