'use client';

import { useState, useEffect } from 'react';
import { useTryOnStore } from '@/store/tryonStore';
import UploadStep from '@/components/tryon/UploadStep';
import ProgressStep from '@/components/tryon/ProgressStep';
import ResultStep from '@/components/tryon/ResultStep';
import LoginModal from '@/components/common/LoginModal';
import Link from 'next/link';
import { ArrowLeft, UserCircle } from 'lucide-react';

export default function TryOnPage() {
  const { step, reset } = useTryOnStore();
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    // 🚨 클라이언트 사이드에서만 토큰 체크
    const token = localStorage.getItem('fiti_access_token');
    if (token) setIsLoggedIn(true);
  }, []);

  const handleLoginSuccess = () => {
    setIsLoggedIn(true);
  };

  const handleLogout = () => {
    localStorage.removeItem('fiti_access_token');
    localStorage.removeItem('fiti_refresh_token');
    setIsLoggedIn(false);
    reset();
  };

  return (
    <div className="flex flex-col h-screen px-6 py-8">
      {/* 상단 네비게이션 */}
      <header className="flex items-center justify-between mb-8 h-10">
        {step === 'upload' ? (
          <Link href="/" className="p-2 -ml-2 rounded-full hover:bg-neutral-100 transition-colors">
            <ArrowLeft className="w-5 h-5 text-neutral-600" />
          </Link>
        ) : step === 'result' ? (
          <button onClick={reset} className="p-2 -ml-2 rounded-full hover:bg-neutral-100 transition-colors">
            <ArrowLeft className="w-5 h-5 text-neutral-600" />
          </button>
        ) : (
          <div className="w-9" /> // 빈 공간 유지
        )}
        
        {/* 단계 표시 (옵션) */}
        <div className="text-xs font-medium tracking-widest text-neutral-400 uppercase">
          {step === 'upload' ? 'STEP 1/2' : step === 'processing' ? 'PROCESSING' : 'RESULT'}
        </div>
        
        {/* 로그인 상태 토글 */}
        <button 
          onClick={() => isLoggedIn ? handleLogout() : setIsLoginOpen(true)}
          className="p-2 -mr-2 rounded-full hover:bg-neutral-100 transition-colors group relative"
        >
          <UserCircle className={`w-6 h-6 ${isLoggedIn ? 'text-blue-500' : 'text-neutral-400'}`} />
          <span className="absolute top-10 right-0 w-max bg-black text-white text-xs px-2 py-1 rounded opacity-0 group-hover:opacity-100 transition-opacity">
            {isLoggedIn ? '로그아웃' : '로그인'}
          </span>
        </button>
      </header>

      {/* 상태에 따른 화면 렌더링 */}
      <main className="flex-1 relative">
        {step === 'upload' && <UploadStep />}
        {step === 'processing' && <ProgressStep />}
        {step === 'result' && <ResultStep />}
      </main>

      <LoginModal 
        isOpen={isLoginOpen} 
        onClose={() => setIsLoginOpen(false)} 
        onLoginSuccess={handleLoginSuccess}
      />
    </div>
  );
}
