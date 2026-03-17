import { useEffect, useRef, useState, useCallback } from 'react';
import { Mic, MicOff, Activity, LogOut, Trash2, User2 } from 'lucide-react';

// Components
import WaveformVisualizer from './components/WaveformVisualizer';
import Transcript from './components/Transcript';
import ActionLog from './components/ActionLog';
import OrderDashboard from './components/OrderDashboard';
import AgentStatus from './components/AgentStatus';

// Utilities
import LPCMPlayer from './utils/audioUtils';
import './index.css';

/**
 * Main Application Component for Xaya AI Assistant.
 * Handles:
 * 1. User authentication/session management.
 * 2. Microphone stream capture and Chunking.
 * 3. WebSocket communication with the Sonic backend.
 * 4. Audio playback of AI responses via LPCMPlayer.
 * 5. Dashboard view of orders.
 */
function App() {
  // ── UI State ──
  const [activeTab, setActiveTab] = useState('chat');
  const [isRecording, setIsRecording] = useState(false);
  const [agentState, setAgentState] = useState('idle');
  const [session, setSession] = useState(() => localStorage.getItem('hackathon_session'));
  const [connectionError, setConnectionError] = useState(false);

  // ── Chat & Action State ──
  const [transcript, setTranscript] = useState([]);
  const [actionLogs, setActionLogs] = useState([]);
  const [interimTranscript, setInterimTranscript] = useState("");
  const [reasoning, setReasoning] = useState("");

  // ── Audio Ingestion Refs & State ──
  const [analyser, setAnalyser] = useState(null);
  const audioContextRef = useRef(null);
  const sourceNodeRef = useRef(null);
  const processorRef = useRef(null);
  const streamRef = useRef(null);

  // ── Audio Playback & Communication Refs ──
  const lpcmPlayer = useRef(new LPCMPlayer());
  const socketRef = useRef(null);
  const isRecordingRef = useRef(false);
  const lastAssistantText = useRef(""); // To prevent duplicate text display

  // ── Handlers ──

  const handleLogin = () => {
    const newSession = "test_user";
    localStorage.setItem('hackathon_session', newSession);
    setSession(newSession);
  };

  const clearDemo = () => {
    setTranscript([]);
    setActionLogs([]);
    setInterimTranscript("");
    setReasoning("");
  };

  const handleLogout = () => {
    lpcmPlayer.current.stopAll();
    // Stop mic
    if (processorRef.current) processorRef.current.disconnect();
    if (streamRef.current) streamRef.current.getTracks().forEach(t => t.stop());
    if (socketRef.current) {
        socketRef.current.onclose = null;
        socketRef.current.close();
    }
    localStorage.removeItem('hackathon_session');
    window.location.reload();
  };

  /**
   * Initialize Microphone and WebSocket on mount/session change.
   */
  useEffect(() => {
    if (!session) return;

    const connect = () => {
      // ── Backend URL Selection ──
      // Defaulting to local WebSocket endpoint for the demo.
      const backendUrl = import.meta.env.VITE_BACKEND_URL || "ws://localhost:8000";
      const wsUrl = `${backendUrl}/ws/${session}`;
      console.log(`[Socket] Connecting to ${wsUrl}`);
      
      const ws = new WebSocket(wsUrl);
      socketRef.current = ws;

      ws.onopen = () => {
        console.log("[Socket] Connected to backend");
        setConnectionError(false);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          console.log(`[Socket] Message from backend: ${msg.type}`, msg.data?.substring?.(0, 50));
          handleBackendMessage(msg);
        } catch (e) {
          console.error("[Socket] Failed to parse message", e);
        }
      };

      ws.onclose = () => {
        console.warn("[Socket] Closed. Attempting reconnect...");
        setConnectionError(true);
        setTimeout(connect, 3000);
      };
    };

    connect();

    return () => {
      if (socketRef.current) socketRef.current.close();
    };
  }, [session]);

  /**
   * Routes messages received from the Sonic Backend to the appropriate UI state.
   */
  const handleBackendMessage = (msg) => {
    switch(msg.type) {
      case 'transcript':
        // Backend sends accumulated user text — just replace the current user bubble
        setInterimTranscript(msg.data);
        setTranscript(prev => {
            const newTranscript = [...prev];
            const last = newTranscript.length > 0 ? newTranscript[newTranscript.length - 1] : null;
            
            // Update existing user bubble (same turn)
            if (last && last.role === 'user') {
                newTranscript[newTranscript.length - 1] = { ...last, text: msg.data };
                return newTranscript;
            }
            
            // New bubble after assistant response
            return [...prev, { role: 'user', text: msg.data, id: Date.now() }];
        });
        break;
      case 'text':
        // AI Text response: Join chunks for the same contentName or consecutive assistant messages
        if (msg.data) {
            setTranscript(prev => {
                const newTranscript = [...prev];
                const last = newTranscript.length > 0 ? newTranscript[newTranscript.length - 1] : null;

                // 1. DEDUPLICATION: If this contentName + text has already been added as the last message, skip
                if (last && last.role === 'assistant' && last.contentName === msg.contentName && last.text.includes(msg.data)) {
                    return prev;
                }

                // 2. JOINING: If same contentName OR last was assistant and we have no contentName yet
                if (last && last.role === 'assistant' && (last.contentName === msg.contentName || !last.contentName)) {
                    last.text += msg.data;
                    last.contentName = msg.contentName;
                    return newTranscript;
                }

                // 3. NEW BUBBLE
                return [...prev, { 
                    role: 'assistant', 
                    text: msg.data, 
                    id: msg.contentName || Date.now(),
                    contentName: msg.contentName 
                }];
            });
        }
        break;
      case 'audio':
        lpcmPlayer.current.playChunk(msg.data);
        break;
      case 'state':
        setAgentState(msg.data);
        break;
      case 'action':
        setActionLogs(prev => [{ text: msg.data, time: new Date().toLocaleTimeString() }, ...prev]);
        break;
      case 'reasoning':
        // Guardrail/AI internal reasoning
        setReasoning(msg.data);
        break;
    }
  };

  /**
   * Toggle between recording and idle states.
   */
  const toggleRecording = () => {
    if (isRecordingRef.current) {
        stopRecording();
    } else {
        startRecording();
    }
  };

  /**
   * Starts capturing microphone audio and streaming it to the backend via WebSocket.
   */
  const startRecording = async () => {
    try {
      // 1. Init/Resume Audio Context
      if (!audioContextRef.current) {
         audioContextRef.current = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
      }
      if (audioContextRef.current.state === 'suspended') {
          await audioContextRef.current.resume();
      }
      
      const newAnalyser = audioContextRef.current.createAnalyser();
      setAnalyser(newAnalyser);
      
      // 2. Clear state and notify backend
      console.log("[Mic] Starting recording...");
      lpcmPlayer.current.init(); 
      if (socketRef.current?.readyState === WebSocket.OPEN) {
          socketRef.current.send("START_RECORDING");
          console.log("[Socket] Sent START_RECORDING");
      }
      setIsRecording(true);
      isRecordingRef.current = true;
      setInterimTranscript("");
      
      // Add a placeholder user message to show activity
      setTranscript(prev => [...prev, { role: 'user', text: "...", id: "interim_" + Date.now() }]);
      
      // Clear last interim user message to start fresh
      // (Optional: but good for clarity)

      // 3. Setup Mic Stream
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      sourceNodeRef.current = audioContextRef.current.createMediaStreamSource(stream);
      
      // 4. Create Processor
      processorRef.current = audioContextRef.current.createScriptProcessor(4096, 1, 1);
      processorRef.current.onaudioprocess = (e) => {
        if (socketRef.current?.readyState === WebSocket.OPEN && isRecordingRef.current) {
          const input = e.inputBuffer.getChannelData(0);
          const pcm = new Int16Array(input.length);
          for (let i = 0; i < input.length; i++) {
             pcm[i] = Math.max(-1, Math.min(1, input[i])) * 0x7FFF;
          }
          socketRef.current.send(pcm.buffer);
        }
      };

      sourceNodeRef.current.connect(newAnalyser);
      newAnalyser.connect(processorRef.current);
      processorRef.current.connect(audioContextRef.current.destination);

    } catch (err) {
      console.error("Microphone access failed", err);
      setIsRecording(false);
      isRecordingRef.current = false;
    }
  };

  const stopRecording = () => {
    console.log("[Mic] Stopping recording...");
    setIsRecording(false);
    isRecordingRef.current = false;
    setAgentState('idle'); 
    
    // Stop Mic
    if (processorRef.current) { processorRef.current.disconnect(); processorRef.current = null; }
    if (sourceNodeRef.current) { sourceNodeRef.current.disconnect(); sourceNodeRef.current = null; }
    if (streamRef.current) { streamRef.current.getTracks().forEach(t => t.stop()); streamRef.current = null; }
    
    if (socketRef.current?.readyState === WebSocket.OPEN) {
        socketRef.current.send("STOP_RECORDING");
        console.log("[Socket] Sent STOP_RECORDING");
    }
  };

  // ── Render Helpers ──

  if (!session) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center p-4 relative z-10">
        <div className="glass-panel p-10 w-full max-w-md text-center">
            <div className="w-24 h-24 bg-gradient-to-br from-blue-600 to-indigo-700 rounded-3xl mx-auto mb-8 flex items-center justify-center shadow-2xl transform hover:rotate-6 transition-transform">
                <Activity size={48} className="text-white" />
            </div>
          <h1 className="text-4xl font-extrabold text-slate-900 mb-3 tracking-tight">XAYA</h1>
          <p className="text-slate-500 mb-10 text-lg">Your intelligent voice-first shopping assistant.</p>
          <button 
            onClick={handleLogin}
            className="w-full py-4 bg-blue-600 text-white rounded-2xl font-bold text-xl hover:bg-blue-700 transition-all shadow-[0_10px_20px_-5px_rgba(37,99,235,0.4)] hover:-translate-y-1"
          >
            Login
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-[#f0f4f8] text-slate-900 font-sans overflow-hidden">
      {/* Slim Sidebar */}
      <nav className="w-14 bg-white/60 backdrop-blur-xl border-r border-slate-200/50 flex flex-col items-center py-5 gap-4 z-20 shadow-sm">
        <div className="w-9 h-9 bg-gradient-to-br from-blue-600 to-indigo-600 rounded-lg flex items-center justify-center text-white shadow-md">
            <Activity size={18} />
        </div>
        <div className="mt-auto flex flex-col gap-3">
            <button onClick={clearDemo} className="p-2.5 text-slate-400 hover:bg-red-50 hover:text-red-500 rounded-lg transition-all" title="Clear Chat">
                <Trash2 size={16} />
            </button>
            <button onClick={handleLogout} className="p-2.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 rounded-lg transition-all" title="Logout">
                <LogOut size={16} />
            </button>
        </div>
      </nav>

      {/* ──── Left Panel: Chat + Activity + Controls ──── */}
      <div className="flex-1 flex flex-col min-w-0 z-10">
        {/* Header */}
        <div className="px-6 pt-5 pb-3 shrink-0">
            <h1 className="text-lg font-bold text-slate-800 tracking-tight">Xaya - Voice Assist for the AYA Store</h1>
            <AgentStatus state={agentState} connectionError={connectionError} />
        </div>

        {/* Chat Transcript */}
        <div className="flex-[3] mx-5 mb-2 min-h-0 glass-panel overflow-hidden relative shadow-lg">
            <Transcript lines={transcript} isThinking={agentState === 'thinking'} />
        </div>

        {/* Activity Log */}
        <div className="flex-[2] mx-5 mb-2 min-h-[180px]">
            <div className="bg-white/60 backdrop-blur-md rounded-xl border border-slate-200/40 shadow-sm h-full flex flex-col">
                <div className="px-4 py-2 border-b border-slate-100 flex items-center gap-2 shrink-0">
                    <div className="w-1.5 h-1.5 rounded-full bg-emerald-400"></div>
                    <h3 className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Activity Log</h3>
                </div>
                <div className="px-4 py-2 flex-1 overflow-y-auto custom-scrollbar">
                    <ActionLog logs={actionLogs} />
                </div>
            </div>
        </div>

        {/* Voice Control Bar — docked at bottom, centered */}
        <div className="mx-5 mb-4 shrink-0">
            <div className="bg-white/70 backdrop-blur-md rounded-xl border border-slate-200/40 shadow-sm px-4 py-2.5 flex items-center justify-center gap-4">
                <button 
                    onClick={toggleRecording}
                    className={`w-9 h-9 rounded-full flex items-center justify-center transition-all shadow-md active:scale-90 shrink-0 ${
                        isRecording 
                            ? 'bg-red-500 shadow-red-200 animate-pulse-record' 
                            : 'bg-blue-600 hover:bg-blue-700 shadow-blue-200'
                    }`}
                >
                    {isRecording ? <MicOff size={16} className="text-white" /> : <Mic size={16} className="text-white" />}
                </button>
                <div className="w-48 h-8 overflow-hidden flex items-center">
                    <WaveformVisualizer analyser={analyser} isRecording={isRecording} />
                </div>
                <span className="text-[10px] font-medium text-slate-400 uppercase tracking-wider shrink-0">
                    {isRecording ? 'Listening...' : 'Press to speak'}
                </span>
            </div>
        </div>
      </div>

      {/* ──── Right Panel: Orders + Guardrail ──── */}
      <div className="w-[380px] flex flex-col border-l border-slate-200/50 bg-white/40 backdrop-blur-xl z-10 overflow-hidden shadow-sm">
        {/* Orders Dashboard */}
        <div className="flex-1 min-h-0 flex flex-col">
            <div className="px-5 pt-5 pb-3 shrink-0 flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-400"></div>
                <h3 className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">My Orders</h3>
            </div>
            <div className="flex-1 px-5 pb-3 overflow-y-auto custom-scrollbar">
                <OrderDashboard user_id={session} />
            </div>
        </div>

        {/* Guardrail + Info Footer */}
        <div className="shrink-0 border-t border-slate-200/50 p-4 flex flex-col gap-3 max-h-[240px] overflow-y-auto custom-scrollbar">
            {/* Guardrail Reasoning */}
            {reasoning && (
                <div className="bg-gradient-to-r from-blue-50 to-indigo-50 rounded-xl p-3.5 border border-blue-100 shadow-sm animate-fade-in-up">
                    <h4 className="text-[10px] font-bold text-blue-600 uppercase tracking-widest mb-1.5 flex items-center gap-1.5">
                        <Activity size={10} />
                        Nova 2 Lite - Guardrail Reasoning
                    </h4>
                    <p className="text-[11px] text-slate-600 leading-relaxed italic">
                        "{reasoning}"
                    </p>
                </div>
            )}

            {/* Info Card */}
            <div className="bg-gradient-to-br from-blue-600 to-indigo-600 rounded-xl p-4 text-white shadow-[0_4px_20px_rgba(59,130,246,0.3)]">
                <p className="text-[11px] text-white/90 leading-relaxed font-medium">
                    Powered by <span className="text-white font-bold">Amazon Nova Sonic</span> & <span className="text-white font-bold">Nova Lite</span> — real-time voice assistance for order tracking and modifications.
                </p>
            </div>
        </div>
      </div>
    </div>
  );
}

export default App;
