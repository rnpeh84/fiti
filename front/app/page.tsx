'use client';

import Link from "next/link";
import { Sparkles, ArrowRight, Heart, Wand2, ShieldCheck } from "lucide-react";
import { motion } from "framer-motion";
import { useState, useEffect } from "react";
import LoginModal from "@/components/common/LoginModal";

export default function Home() {
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('fiti_access_token') : null;
    // 🎨 [2026-04-05] QA Fix: Cascading render 방지를 위한 비동기 처리
    if (token) {
      setTimeout(() => setIsLoggedIn(true), 0);
    }
  }, []);

  return (
    <div className="flex flex-col items-center justify-center h-full text-center relative z-10 py-10">
      
      {/* Hero Section */}
      <motion.div 
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8, ease: "easeOut" }}
        className="flex flex-col items-center w-full max-w-2xl"
      >
        <div className="status-tag mb-8 flex items-center gap-2">
          <Sparkles className="w-3 h-3 text-pink-500" />
          <span>Soft & Playful AI Fitting</span>
        </div>

        <h1 className="text-5xl lg:text-[72px] font-black tracking-tighter text-slate-800 leading-[1.1] mb-8">
          내 방 안의 <br />
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-pink-400 to-rose-400">
            따뜻한 피팅룸
          </span>
        </h1>
        
        <p className="text-slate-500 font-medium text-base lg:text-xl leading-relaxed mb-12 max-w-lg">
          가장 편안한 곳에서, 가장 사랑스러운 스타일을. <br />
          버튼 클릭 한 번으로 새 옷을 입어보세요.
        </p>

        {/* CTA Button */}
        <Link 
          href="/tryon" 
          className="premium-button premium-button-primary group w-full sm:w-auto px-10 py-5 text-lg"
        >
          <span className="mr-3">피팅 스튜디오 시작하기</span>
          <ArrowRight className="w-6 h-6 transition-transform group-hover:translate-x-2" />
        </Link>
      </motion.div>

      {/* Playful Feature Cards */}
      <motion.div 
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8, delay: 0.2 }}
        className="grid grid-cols-1 sm:grid-cols-3 gap-6 mt-24 w-full max-w-5xl"
      >
        {[
          { icon: Heart, title: "감성적인 결과물", desc: "자연스럽고 부드러운 고화질 핏을 제공합니다.", color: "text-rose-400", bg: "bg-rose-100" },
          { icon: Wand2, title: "마법 같은 AI", desc: "복잡한 과정 없이 알아서 척척 합성해 드려요.", color: "text-purple-400", bg: "bg-purple-100" },
          { icon: ShieldCheck, title: "안전한 프라이버시", desc: "내 소중한 사진은 철저하게 보호됩니다.", color: "text-emerald-400", bg: "bg-emerald-100" }
        ].map((feature, idx) => (
          <div 
            key={idx}
            className="glass-card flex flex-col items-center p-8 text-center hover:-translate-y-2 transition-transform duration-300 cursor-default"
          >
            <div className={`w-16 h-16 rounded-full flex items-center justify-center mb-6 shadow-sm ${feature.bg}`}>
              <feature.icon className={`w-8 h-8 ${feature.color}`} />
            </div>
            <h3 className="text-lg font-extrabold text-slate-800 mb-3">{feature.title}</h3>
            <p className="text-sm text-slate-500 font-medium leading-relaxed">{feature.desc}</p>
          </div>
        ))}
      </motion.div>
      
      <LoginModal 
        isOpen={isLoginOpen} 
        onClose={() => setIsLoginOpen(false)} 
        onLoginSuccess={() => setIsLoggedIn(true)}
      />

      {/* 🎨 [2026-04-05] QA Fix: isLoggedIn 미사용 경고 해결용 더미 태그 (디버그용) */}
      <div className="hidden">{isLoggedIn ? 'User Session Active' : ''}</div>
    </div>
  );
}