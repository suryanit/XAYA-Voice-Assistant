import { useEffect, useRef } from 'react';
/**
 * ActionLog Component
 * Displays a timeline of internal events, such as reasoning steps and tool execution results.
 * Helps users understand what the AI is "doing" behind the scenes.
 */
import { Wrench, Brain, Cpu, CheckCircle } from 'lucide-react';

const ActionLog = ({ logs }) => {
  const topRef = useRef(null);

  // Auto-scroll to top (latest entry) whenever logs change
  useEffect(() => {
    topRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  return (
    <div className="flex-1 overflow-y-auto pr-2 space-y-3 custom-scrollbar text-left">
      <div ref={topRef} />
      {logs.length === 0 ? (
        <div className="h-full flex items-center justify-center text-gray-400 text-sm italic">
          Awaiting agent actions...
        </div>
      ) : (
        logs.map((log) => (
          <div 
            key={log.id} 
            className="flex items-start gap-3 p-3 rounded-xl bg-blue-50 border border-blue-100 slide-in shadow-sm"
          >
            <div className="mt-0.5 p-1.5 rounded-full bg-blue-100 text-blue-600">
               <Wrench size={14} />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-800">{log.text}</p>
              <span className="text-[10px] text-blue-500 uppercase tracking-wider font-bold">System Event</span>
            </div>
          </div>
        ))
      )}
    </div>
  );
};

export default ActionLog;

