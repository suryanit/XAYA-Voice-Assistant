/**
 * AgentStatus Component
 * Displays the current state of the AI assistant (Ready, Thinking, Speaking)
 * using animates pills and icons.
 */
import { CheckCircle2, Loader2, Volume2, WifiOff } from 'lucide-react';

const AgentStatus = ({ status }) => {
  const getStatusConfig = () => {
    switch(status) {
      case 'listening':
        return {
          text: 'Listening...',
          color: 'text-red-600',
          bg: 'bg-red-50',
          border: 'border-red-200',
          icon: <Mic size={16} className="animate-pulse" />
        };
      case 'thinking':
        return {
          text: 'Thinking...',
          color: 'text-purple-600',
          bg: 'bg-purple-50',
          border: 'border-purple-200',
          icon: <Loader2 size={16} className="animate-spin" />
        };
      case 'speaking':
        return {
          text: 'Speaking...',
          color: 'text-blue-600',
          bg: 'bg-blue-50',
          border: 'border-blue-200',
          icon: <CheckCircle2 size={16} /> // Or an audio wave icon
        };
      default:
        // idle
        return {
          text: 'Ready',
          color: 'text-gray-500',
          bg: 'bg-gray-100',
          border: 'border-gray-200',
          icon: <div className="w-2 h-2 rounded-full bg-gray-400" />
        };
    }
  };

  const config = getStatusConfig();

  return (
    <div className={`flex items-center gap-2 px-4 py-1.5 rounded-full border ${config.bg} ${config.border} ${config.color} transition-colors duration-300 shadow-sm inline-flex`}>
      {config.icon}
      <span className="text-sm font-medium tracking-wide">{config.text}</span>
    </div>
  );
};

export default AgentStatus;
