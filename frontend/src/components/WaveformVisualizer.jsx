/**
 * WaveformVisualizer Component
 * Provides real-time visual feedback of the user's voice input using the Web Audio API.
 * Uses a Canvas element to render smooth, dynamic frequency bars.
 */
import { useEffect, useRef } from 'react';

const WaveformVisualizer = ({ analyser, isRecording }) => {
  const canvasRef = useRef(null);
  const animationRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;

    const draw = () => {
      // Background matches the light panel
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, width, height);

      if (!isRecording || !analyser) {
        // Draw a calm, flat line when idle
        ctx.lineWidth = 2;
        ctx.strokeStyle = '#e8eaed'; 
        
        ctx.beginPath();
        ctx.moveTo(0, height / 2);
        ctx.lineTo(width, height / 2);
        ctx.stroke();
        
        animationRef.current = requestAnimationFrame(draw);
        return;
      }

      // Draw active waveform
      const bufferLength = analyser.frequencyBinCount;
      const dataArray = new Uint8Array(bufferLength);
      analyser.getByteTimeDomainData(dataArray);

      // Create a premium gradient for the wave
      const gradient = ctx.createLinearGradient(0, 0, width, 0);
      gradient.addColorStop(0, '#4285F4'); // Google Blue
      gradient.addColorStop(0.5, '#34A853'); // Google Green
      gradient.addColorStop(1, '#4285F4'); 

      ctx.lineWidth = 3;
      ctx.strokeStyle = gradient;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.shadowBlur = 10;
      ctx.shadowColor = 'rgba(66, 133, 244, 0.4)';

      ctx.beginPath();
      
      const sliceWidth = width * 1.0 / bufferLength;
      let x = 0;

      for (let i = 0; i < bufferLength; i++) {
        const v = dataArray[i] / 128.0;
        const y = v * height / 2;

        if (i === 0) {
          ctx.moveTo(x, y);
        } else {
          ctx.lineTo(x, y);
        }

        x += sliceWidth;
      }

      ctx.lineTo(width, height / 2);
      ctx.stroke();

      animationRef.current = requestAnimationFrame(draw);
    };

    draw();

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [analyser, isRecording]);

  return (
    <div className="w-full max-w-2xl h-24 rounded-3xl overflow-hidden bg-white relative group transition-all duration-500 shadow-inner">
       <canvas 
         ref={canvasRef} 
         width={800} 
         height={96} 
         className="w-full h-full"
       />
       
    </div>
  );
};

export default WaveformVisualizer;
