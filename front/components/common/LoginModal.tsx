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
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    const endpoint = isLoginView ? '/api/v1/auth/login' : '/api/v1/auth/register';
    
    // 🚨 6차 지적사항 반영: 아이디(username) 기반 페이로드 구성
    const bodyPayload = isLoginView 
      ? { username, password } 
      : { username, password, email: email || undefined, name: name || undefined };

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
        const loginRes = await fetch(`${apiUrl}/api/v1/auth/login`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username, password }),
        });
        
        const loginData = await loginRes.json();
        if (loginRes.ok) {
          localStorage.setItem('fiti_access_token', loginData.access_token);
          localStorage.setItem('fiti_refresh_token', loginData.refresh_token);
          onLoginSuccess();
          onClose();
        } else {
          setIsLoginView(true);
          setError('가입은 완료되었으나 자동 로그인에 실패했습니다. 직접 로그인해 주세요.');
        }
      }
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('알 수 없는 오류가 발생했습니다.');
      }
    } finally {
      setLoading(false);
    }
  };

  const toggleView = () => {
    setIsLoginView(!isLoginView);
    setError('');
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-pink-100/40 backdrop-blur-md p-4">
      <div className="glass-card w-full max-w-[380px] p-8 rounded-[40px] relative shadow-2xl">
        <button onClick={onClose} className="absolute top-6 right-6 p-2 bg-pink-50 rounded-full text-pink-400 hover:bg-pink-100 hover:text-pink-600 transition-colors">
          <X className="w-5 h-5" />
        </button>
        
        <div className="mb-8 mt-2">
          <h2 className="text-2xl font-black tracking-tight text-slate-800 mb-2">{isLoginView ? 'Welcome Back ✨' : 'Join FITI 💖'}</h2>
          <p className="text-sm text-slate-500 font-medium">
            {isLoginView ? '다시 만나서 반가워요!' : '나만의 피팅 스튜디오를 만들어보세요.'}
          </p>
        </div>
        
        {error && (
          <div className="mb-6 p-4 bg-red-50 text-red-500 text-xs font-bold rounded-2xl border border-red-100 text-center">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="relative">
            <User className="absolute left-4 top-4 w-5 h-5 text-pink-300" />
            <input 
              type="text" 
              placeholder="아이디 (Username)" 
              required
              minLength={4}
              className="w-full pl-12 pr-4 py-4 bg-pink-50/50 border border-pink-100 rounded-3xl text-sm focus:outline-none focus:ring-2 focus:ring-pink-300 transition-all font-medium text-slate-700"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>

          {!isLoginView && (
            <div className="relative">
              <Mail className="absolute left-4 top-4 w-5 h-5 text-pink-300" />
              <input 
                type="email" 
                placeholder="이메일 (선택사항)" 
                className="w-full pl-12 pr-4 py-4 bg-pink-50/50 border border-pink-100 rounded-3xl text-sm focus:outline-none focus:ring-2 focus:ring-pink-300 transition-all font-medium text-slate-700"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
          )}
          
          <div className="relative">
            <Lock className="absolute left-4 top-4 w-5 h-5 text-pink-300" />
            <input 
              type="password" 
              placeholder="비밀번호" 
              required
              minLength={8}
              className="w-full pl-12 pr-4 py-4 bg-pink-50/50 border border-pink-100 rounded-3xl text-sm focus:outline-none focus:ring-2 focus:ring-pink-300 transition-all font-medium text-slate-700"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          <button 
            type="submit" 
            disabled={loading}
            className="premium-button premium-button-primary w-full mt-4 py-4 text-base"
          >
            {loading ? '처리중이에요...' : (isLoginView ? '로그인하기' : '가입 완료하기')}
          </button>
        </form>

        <div className="mt-8 pt-6 border-t border-pink-50 text-center">
          <button 
            onClick={toggleView}
            className="text-[13px] text-pink-400 font-bold hover:text-pink-600 transition-colors"
          >
            {isLoginView ? '아직 계정이 없으신가요? 가입하기' : '이미 계정이 있으신가요? 로그인'}
          </button>
        </div>

        <div className="mt-6 flex items-start gap-3 p-4 bg-pink-50/50 rounded-2xl border border-pink-100/50">
           <Info className="w-4 h-4 text-pink-400 mt-0.5 shrink-0" />
           <p className="text-[11px] text-slate-500 leading-relaxed font-medium">
             테스트를 위해 자유롭게 가입하시거나,<br /> 
             기존 계정으로 로그인해주세요.
           </p>
        </div>
      </div>
    </div>
  );
}
