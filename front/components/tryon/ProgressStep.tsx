'use client';

import { useTryOnStore } from '@/store/tryonStore';
import { motion, AnimatePresence } from 'framer-motion';
import { useEffect, useState } from 'react';

export default function ProgressStep() {
  const { progressStatus, progressPct } = useTryOnStore();
  const [quote, setQuote] = useState("데이터를 정밀하게 분석하고 있습니다.");

  const quotes = [
    "당신의 체형을 입체적으로 스캔 중입니다.",
    "의류의 질감과 조명을 동기화하는 중입니다.",
    "가장 자연스러운 핏을 계산하고 있습니다.",
    "마지막 디테일을 보정하고 있습니다."
  ];

  useEffect(() => {
    const interval = setInterval(() => {
      setQuote(quotes[Math.floor(Math.random() * quotes.length)]);
    }, 3000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex flex-col items-center justify-center h-full min-h-[80vh] bg-white px-8">
      
      {/* 🎨 [2026-04-03] UX Curator: 브랜드 시그니처 '광원 스캔' 연출 */}
      <div className="relative w-48 h-48 mb-20 flex items-center justify-center">
        {/* 외곽 가이드 링 */}
        <div className="absolute inset-0 border-[0.5px] border-neutral-100 rounded-full" />
        <div className="absolute inset-4 border-[0.5px] border-neutral-50 rounded-full" />
        
        {/* 회전하는 미세한 빛 (Primary Focus) */}
        <motion.div 
          animate={{ rotate: 360 }}
          transition={{ duration: 3, repeat: Infinity, ease: "linear" }}
          className="absolute inset-0"
        >
          <div className="w-1.5 h-1.5 bg-black rounded-full absolute -top-0.5 left-1/2 -translate-x-1/2 shadow-[0_0_15px_rgba(0,0,0,0.5)]" />
        </motion.div>

        {/* 중앙 퍼센트 (Large Typography) */}
        <div className="flex flex-col items-center">
          <span className="text-[56px] font-bold tracking-tighter leading-none text-black">{progressPct}%</span>
          <div className="flex items-center gap-2 mt-4">
             <div className="w-1 h-1 rounded-full bg-blue-500 animate-pulse" />
             <span className="text-[10px] font-black text-neutral-300 tracking-[0.3em] uppercase">Computing</span>
          </div>
        </div>

        {/* 배경 앰비언트 라이트 */}
        <motion.div 
          animate={{ 
            scale: [1, 1.15, 1], 
            opacity: [0.05, 0.1, 0.05] 
          }}
          transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
          className="absolute inset-[-40px] bg-blue-500 rounded-full blur-[80px] -z-10"
        />
      </div>

      <div className="text-center space-y-6 max-w-[280px]">
        <h3 className="text-2xl font-bold tracking-tight text-black">{progressStatus}</h3>
        
        <AnimatePresence mode="wait">
          <motion.p 
            key={quote}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.5 }}
            className="text-[15px] text-neutral-400 font-medium leading-relaxed min-h-[44px]"
          >
            {quote}
          </motion.p>
        </AnimatePresence>
      </div>

      {/* 🎨 [2026-04-03] Bottom Thumb Zone: 프로그레스 바 하단 이동 */}
      <div className="fixed bottom-28 left-12 right-12 h-[2px] bg-neutral-50 overflow-hidden rounded-full">
        <motion.div 
          initial={{ width: 0 }}
          animate={{ width: `${progressPct}%` }}
          transition={{ duration: 0.5 }}
          className="h-full bg-black shadow-[0_0_8px_rgba(0,0,0,0.2)]"
        />
      </div>

    </div>
  );
}
