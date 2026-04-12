'use client';

import { useTryOnStore } from '@/store/tryonStore';
import { motion, AnimatePresence } from 'framer-motion';
import { useEffect, useState } from 'react';
import { Sparkles, Heart } from 'lucide-react';

const quotes = [
  "색상과 질감을 예쁘게 다듬고 있어요.",
  "거의 다 되어가요! 조금만 기다려주세요.",
  "자연스러운 핏을 위해 요리조리 맞추는 중!",
  "마법 같은 AI가 열심히 일하고 있어요 ✨"
];

export default function ProgressStep() {
  const { progressStatus, progressPct } = useTryOnStore();
  const [quote, setQuote] = useState("예쁜 옷을 몸에 맞추는 중이에요.");

  useEffect(() => {
    const interval = setInterval(() => {
      setQuote(quotes[Math.floor(Math.random() * quotes.length)]);
    }, 3000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="glass-card w-full p-12 flex flex-col items-center justify-center min-h-[500px] relative overflow-hidden">
      
      {/* Playful Animated Elements */}
      <div className="absolute top-10 left-10 text-pink-200 animate-bounce">
        <Heart className="w-8 h-8 fill-pink-100" />
      </div>
      <div className="absolute bottom-10 right-10 text-rose-200 animate-pulse">
        <Sparkles className="w-10 h-10" />
      </div>

      <div className="relative w-40 h-40 mb-12 flex items-center justify-center">
        {/* Soft glowing rings */}
        <motion.div 
          animate={{ scale: [1, 1.2, 1], opacity: [0.3, 0.6, 0.3] }}
          transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
          className="absolute inset-0 bg-pink-200 rounded-full blur-xl"
        />
        <motion.div 
          animate={{ rotate: 360 }}
          transition={{ duration: 4, repeat: Infinity, ease: "linear" }}
          className="absolute inset-2 border-4 border-dashed border-pink-300 rounded-full opacity-50"
        />
        
        {/* Percentage text */}
        <div className="relative z-10 flex flex-col items-center">
          <span className="text-5xl font-black text-pink-500 drop-shadow-sm">{progressPct}<span className="text-2xl">%</span></span>
        </div>
      </div>

      <div className="text-center z-10 w-full max-w-sm">
        <h3 className="text-2xl font-bold text-slate-700 mb-4 bg-white/50 inline-block px-4 py-1 rounded-full">{progressStatus}</h3>
        
        <AnimatePresence mode="wait">
          <motion.p 
            key={quote}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.5 }}
            className="text-slate-500 font-medium h-12"
          >
            {quote}
          </motion.p>
        </AnimatePresence>

        {/* Soft Progress Bar */}
        <div className="w-full h-3 bg-pink-50 rounded-full overflow-hidden mt-6 shadow-inner">
          <motion.div 
            initial={{ width: 0 }}
            animate={{ width: `${progressPct}%` }}
            transition={{ duration: 0.5 }}
            className="h-full bg-gradient-to-r from-pink-300 to-rose-400 rounded-full"
          />
        </div>
      </div>
    </div>
  );
}