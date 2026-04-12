'use client';

import { useTryOnStore } from '@/store/tryonStore';
import { Download, RefreshCcw, Heart } from 'lucide-react';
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
    <div className="glass-card w-full max-w-lg p-6 sm:p-10 flex flex-col items-center">
      <div className="status-tag mb-6 flex items-center gap-2">
        <Heart className="w-4 h-4 fill-pink-400 text-pink-400" />
        <span>완벽한 핏 완성!</span>
      </div>

      <motion.div 
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.8, type: "spring", bounce: 0.4 }}
        className="relative w-full aspect-[3/4] bg-pink-50 rounded-[40px] overflow-hidden shadow-xl border-[6px] border-white z-10"
      >
        {resultUrl ? (
          <img 
            src={resultUrl.startsWith('http') ? resultUrl : `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}${resultUrl}`} 
            alt="Virtual Try-on Result" 
            className="w-full h-full object-cover"
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center text-pink-300 font-bold">
            결과를 불러오는 중입니다...
          </div>
        )}
      </motion.div>

      <div className="mt-8 text-center px-4 w-full">
         <p className="text-slate-500 font-medium mb-8">
           새로운 스타일이 정말 잘 어울려요! <br />
           사진을 저장하거나 친구들에게 자랑해보세요.
         </p>

         <div className="flex flex-col sm:flex-row gap-4 w-full">
            <button 
              onClick={handleDownload}
              className="premium-button premium-button-primary flex-1 flex items-center justify-center gap-2 py-4"
            >
              <Download className="w-5 h-5" />
              <span>사진 저장하기</span>
            </button>
            <button 
              onClick={reset}
              className="premium-button premium-button-secondary px-6 py-4 flex items-center justify-center gap-2"
            >
              <RefreshCcw className="w-5 h-5" />
              <span className="sm:hidden">다시 해보기</span>
            </button>
         </div>
      </div>
    </div>
  );
}