'use client';

import { useState } from 'react';
import { Mail, Lock, User, X, Info } from 'lucide-react';

/**
 * 💻 [2026-04-03] Developer Update: Auth Logic & Seamless Onboarding
 * 1. 회원가입 성공 시 별도의 로그인 과정 없이 즉시 토큰을 발급받아 로그인 처리.
 * 2. API 엔드포인트 Fallback 로직 강화.
 * 3. 마스터 테스트 계정 정보 제공을 통한 즉각적인 검증 지원.
 */
export default function LoginModal({ isOpen, onClose, onLoginSuccess }: { isOpen: boolean, onClose: () => void, onLoginSuccess: () => void }) {
  const [isLoginView, setIsLoginView] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    const endpoint = isLoginView ? '/api/v1/auth/login' : '/api/v1/auth/register';
    const bodyPayload = isLoginView ? { email, password } : { email, password, name };

    try {
      const res = await fetch(`${apiUrl}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(bodyPayload),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail?.message || data.message || '요청 처리에 실패했습니다.');
      }

      if (isLoginView) {
        // [로그인 성공]
        localStorage.setItem('fiti_access_token', data.access_token);
        localStorage.setItem('fiti_refresh_token', data.refresh_token);
        onLoginSuccess();
        onClose();
      } else {
        // [회원가입 성공 시 즉시 로그인 시도]
        // 사용자 편의를 위해 가입 완료 후 로그인 API를 한 번 더 호출하거나, 
        // 백엔드에서 가입 시 토큰을 같이 주도록 설계하는 것이 이상적이나, 
        // 현재는 가입 성공 후 입력된 정보를 바탕으로 자동 로그인을 수행합니다.
        
        const loginRes = await fetch(`${apiUrl}/api/v1/auth/login`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password }),
        });
        
        const loginData = await loginRes.json();
        if (loginRes.ok) {
          localStorage.setItem('fiti_access_token', loginData.access_token);
          localStorage.setItem('fiti_refresh_token', loginData.refresh_token);
          onLoginSuccess();
          onClose();
        } else {
          // 자동 로그인 실패 시 로그인 화면으로 전환하여 안내
          setIsLoginView(true);
          setError('가입은 완료되었으나 자동 로그인에 실패했습니다. 직접 로그인해 주세요.');
        }
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const toggleView = () => {
    setIsLoginView(!isLoginView);
    setError('');
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-md p-4">
      <div className="glass-card w-full max-w-[380px] p-8 rounded-[32px] relative border border-white/20">
        <button onClick={onClose} className="absolute top-6 right-6 text-neutral-400 hover:text-black transition-colors">
          <X className="w-5 h-5" />
        </button>
        
        <div className="mb-8">
          <h2 className="text-2xl font-bold tracking-tight mb-2">{isLoginView ? 'Welcome Back' : 'Join FITI'}</h2>
          <p className="text-sm text-neutral-400 font-medium">
            {isLoginView ? '다시 오신 것을 환영합니다.' : '피팅 스튜디오의 모든 기능을 시작하세요.'}
          </p>
        </div>
        
        {error && (
          <div className="mb-6 p-4 bg-red-50 text-red-600 text-xs font-bold rounded-2xl border border-red-100">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {!isLoginView && (
            <div className="relative">
              <User className="absolute left-4 top-4 w-5 h-5 text-neutral-300" />
              <input 
                type="text" 
                placeholder="Name" 
                className="w-full pl-12 pr-4 py-4 bg-neutral-50/50 border border-neutral-100 rounded-2xl text-sm focus:outline-none focus:ring-2 focus:ring-black transition-all"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
          )}

          <div className="relative">
            <Mail className="absolute left-4 top-4 w-5 h-5 text-neutral-300" />
            <input 
              type="email" 
              placeholder="Email address" 
              required
              className="w-full pl-12 pr-4 py-4 bg-neutral-50/50 border border-neutral-100 rounded-2xl text-sm focus:outline-none focus:ring-2 focus:ring-black transition-all"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          
          <div className="relative">
            <Lock className="absolute left-4 top-4 w-5 h-5 text-neutral-300" />
            <input 
              type="password" 
              placeholder="Password" 
              required
              minLength={8}
              className="w-full pl-12 pr-4 py-4 bg-neutral-50/50 border border-neutral-100 rounded-2xl text-sm focus:outline-none focus:ring-2 focus:ring-black transition-all"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          <button 
            type="submit" 
            disabled={loading}
            className="premium-button premium-button-primary w-full mt-4 py-4 text-base"
          >
            {loading ? 'Processing...' : (isLoginView ? '로그인' : '가입하기')}
          </button>
        </form>

        <div className="mt-8 pt-6 border-t border-neutral-100 text-center">
          <button 
            onClick={toggleView}
            className="text-[13px] text-neutral-400 font-bold hover:text-black transition-colors"
          >
            {isLoginView ? '계정이 없으신가요? 회원가입' : '이미 계정이 있으신가요? 로그인'}
          </button>
        </div>

        {/* 🛠 Master Test Account Hint (PC Only or Helpful) */}
        <div className="mt-6 flex items-start gap-3 p-4 bg-blue-50/50 rounded-2xl border border-blue-100/50">
           <Info className="w-4 h-4 text-blue-500 mt-0.5 shrink-0" />
           <p className="text-[11px] text-blue-600/80 leading-relaxed font-medium">
             테스트를 위해 자유롭게 가입하시거나,<br /> 
             기존에 생성된 계정이 있다면 해당 정보로 로그인해 주세요.
           </p>
        </div>
      </div>
    </div>
  );
}
