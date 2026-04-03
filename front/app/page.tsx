'use client';

import Link from "next/link";
import { ArrowRight, Sparkles, UserCircle, Zap, ShieldCheck, Globe } from "lucide-react";
import { motion } from "framer-motion";
import { useState, useEffect } from "react";
import LoginModal from "@/components/common/LoginModal";

export default function Home() {
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem('fiti_access_token');
    if (token) setIsLoggedIn(true);
  }, []);

  return (
    <div className="flex flex-col min-h-screen bg-white relative">
      
      {/* 🎨 [2026-04-03] UX Curator: Adaptive Header 
          PC에서는 사이드바와 겹치지 않게 우측 상단에 배치 
      */}
      <header className="absolute top-0 left-0 right-0 z-40 flex justify-between items-center px-8 py-8">
        <div className="lg:hidden flex items-center gap-2">
          <div className="w-9 h-9 bg-black rounded-xl flex items-center justify-center shadow-lg">
            <Sparkles className="text-white w-5 h-5" />
          </div>
          <span className="font-bold text-lg tracking-tighter uppercase">Fiti.</span>
        </div>
        
        <div className="flex-1 lg:flex-none" />
        
        <button 
          onClick={() => {
            if (isLoggedIn) {
              localStorage.removeItem('fiti_access_token');
              setIsLoggedIn(false);
            } else {
              setIsLoginOpen(true);
            }
          }}
          className="group flex items-center gap-3 p-1.5 pr-5 bg-neutral-50 rounded-full border border-neutral-100 hover:bg-neutral-100 transition-all active:scale-95"
        >
          <div className="w-8 h-8 bg-white rounded-full flex items-center justify-center shadow-sm border border-neutral-100">
            <UserCircle className={`w-5 h-5 ${isLoggedIn ? 'text-blue-500' : 'text-neutral-400'}`} />
          </div>
          <span className="text-[11px] font-black tracking-widest uppercase text-neutral-500">
            {isLoggedIn ? 'Log out' : 'Sign in'}
          </span>
        </button>
      </header>

      <main className="flex-1 flex flex-col pt-32 px-8 pb-32">
        
        {/* Mobile Hero Section (Show on LG:hidden) */}
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease: [0.2, 0.8, 0.2, 1] }}
          className="lg:hidden mb-12"
        >
          <div className="status-tag w-fit mb-6">Premium AI Fitting</div>
          <h1 className="text-[44px] leading-[1.05] font-bold tracking-tight text-black mb-8">
            가장 앞선<br />
            기술로<br />
            당신의 <span className="text-neutral-300">핏을.</span>
          </h1>
        </motion.div>

        {/* PC Greeting Section (Show on LG:flex) */}
        <motion.div 
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="hidden lg:block mb-16"
        >
           <div className="status-tag w-fit mb-6">Welcome Back</div>
           <h2 className="text-3xl font-bold tracking-tight text-black mb-4">준비되셨나요?</h2>
           <p className="text-neutral-400 font-medium text-sm leading-relaxed">
             당신의 스타일을 새롭게 정의할 시간입니다.<br />
             스튜디오에 입장하여 피팅을 시작하세요.
           </p>
        </motion.div>

        {/* Feature Cards: 브랜드 통일성 강조 */}
        <div className="grid grid-cols-1 gap-4 mb-12">
           {[
             { icon: Zap, title: "Hyper Realistic", desc: "실제 의류의 질감을 99% 재현합니다." },
             { icon: ShieldCheck, title: "Privacy First", desc: "당신의 데이터는 로컬에서 안전하게 처리됩니다." },
             { icon: Globe, title: "Global Standard", desc: "가장 앞선 Kolors-VTON 엔진을 사용합니다." }
           ].map((feature, idx) => (
             <motion.div 
               key={idx}
               initial={{ opacity: 0, x: -10 }}
               animate={{ opacity: 1, x: 0 }}
               transition={{ delay: 0.2 + idx * 0.1 }}
               className="flex items-center gap-5 p-6 rounded-[24px] bg-neutral-50/50 border border-neutral-100 hover:bg-neutral-50 transition-colors cursor-default"
             >
                <div className="w-12 h-12 bg-white rounded-2xl flex items-center justify-center shadow-sm border border-neutral-100">
                   <feature.icon className="w-5 h-5 text-black" />
                </div>
                <div>
                   <h4 className="text-[13px] font-black tracking-tight text-black uppercase mb-1">{feature.title}</h4>
                   <p className="text-xs text-neutral-400 font-medium">{feature.desc}</p>
                </div>
             </motion.div>
           ))}
        </div>

      </main>

      {/* 🎨 [2026-04-03] Bottom Thumb Zone: 메인 CTA 고정 */}
      <div className="bottom-action-container p-8">
        <Link 
          href="/tryon" 
          className="premium-button premium-button-primary w-full group flex items-center justify-between py-6"
        >
          <span className="text-lg tracking-tight">피팅 스튜디오 시작</span>
          <ArrowRight className="w-6 h-6 transition-transform group-hover:translate-x-1" />
        </Link>
      </div>

      <LoginModal 
        isOpen={isLoginOpen} 
        onClose={() => setIsLoginOpen(false)} 
        onLoginSuccess={() => setIsLoggedIn(true)}
      />
    </div>
  );
}
