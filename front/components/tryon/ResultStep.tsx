'use client';

import { useTryOnStore } from '@/store/tryonStore';
import { Download, RefreshCcw, Share2 } from 'lucide-react';
import { motion } from 'framer-motion';

export default function ResultStep() {
  const { resultUrl, reset } = useTryOnStore();

  const handleDownload = async () => {
    if (!resultUrl) return;
    const fullUrl = resultUrl.startsWith('http') ? resultUrl : `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}${resultUrl}`;
    try {
      const response = await fetch(fullUrl);
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `fiti-fitting-${Date.now()}.jpg`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (e) {
      console.error('Download failed', e);
    }
  };

  return (
    <div className="flex flex-col h-full bg-white">
      
      <div className="flex-1 flex flex-col px-6 pt-12 pb-32 overflow-y-auto custom-scrollbar">
        <header className="mb-10 flex justify-between items-end">
          <div>
            <div className="status-tag mb-4 bg-black text-white border-none">Done</div>
            <h2 className="text-[32px] font-bold tracking-tight text-black leading-tight">완벽한 조화.</h2>
          </div>
          <button className="p-4 rounded-full bg-neutral-100 text-black hover:bg-neutral-200 transition-colors active:scale-90">
            <Share2 className="w-5 h-5" />
          </button>
        </header>

        {/* 🎨 [2026-04-03] UX Curator: 액자 너머의 현실감 강조 */}
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 1, ease: [0.2, 0.8, 0.2, 1] }}
          className="relative w-full aspect-[3/4.5] bg-neutral-50 rounded-[40px] overflow-hidden shadow-[0_32px_80px_rgba(0,0,0,0.12)] border border-neutral-100"
        >
          {resultUrl ? (
            <img 
              src={resultUrl.startsWith('http') ? resultUrl : `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}${resultUrl}`} 
              alt="Virtual Try-on Result" 
              className="w-full h-full object-cover"
            />
          ) : (
            <div className="absolute inset-0 flex items-center justify-center text-neutral-300 font-bold uppercase tracking-widest text-xs">
              Rendering Error
            </div>
          )}
          
          <div className="absolute bottom-8 left-8 right-8 p-5 bg-white/20 backdrop-blur-2xl rounded-3xl border border-white/30 text-white flex justify-between items-center opacity-0 hover:opacity-100 transition-all duration-500">
             <span className="text-[10px] font-black tracking-[0.2em] uppercase">FITI AI Engine v3</span>
             <span className="text-[10px] font-bold opacity-60">Pistine Quality</span>
          </div>
        </motion.div>

        <div className="mt-8 text-center px-4">
           <p className="text-neutral-400 text-sm font-medium leading-relaxed">
             AI가 당신의 체형과 의류의 질감을<br /> 완벽하게 분석하여 합성했습니다.
           </p>
        </div>
      </div>

      {/* 🎨 [2026-04-03] Bottom Thumb Zone: 하단 고정 액션 */}
      <div className="bottom-action-container grid grid-cols-5 gap-3">
        <button 
          onClick={handleDownload}
          className="premium-button premium-button-primary col-span-4 gap-3 py-6"
        >
          <Download className="w-6 h-6" />
          <span className="text-lg">결과 저장하기</span>
        </button>
        
        <button 
          onClick={reset}
          className="premium-button premium-button-secondary col-span-1 p-0 flex items-center justify-center"
          title="다시 하기"
        >
          <RefreshCcw className="w-6 h-6" />
        </button>
      </div>

    </div>
  );
}
