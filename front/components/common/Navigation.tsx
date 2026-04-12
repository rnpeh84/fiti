'use client';

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Sparkles, Home, Shirt, User as UserIcon } from "lucide-react";
import { useState, useEffect, useCallback } from "react";
import LoginModal from "@/components/common/LoginModal";

export default function Navigation() {
  const pathname = usePathname();
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  // 🎨 [2026-04-05] UX Fix: Cascading render 방지를 위한 비동기 처리
  const checkAuth = useCallback(() => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('fiti_access_token') : null;
    if (!!token !== isLoggedIn) {
      setTimeout(() => setIsLoggedIn(!!token), 0);
    }
  }, [isLoggedIn]);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const handleLogout = () => {
    localStorage.removeItem('fiti_access_token');
    localStorage.removeItem('fiti_refresh_token');
    setIsLoggedIn(false);
  };

  const navLinks = [
    { name: 'Home', path: '/', icon: Home },
    { name: 'Try-on', path: '/tryon', icon: Shirt },
  ];

  return (
    <>
      {/* --- PC: Top Navigation --- */}
      <nav className="top-navigation">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-pink-100 rounded-2xl flex items-center justify-center shadow-inner">
            <Sparkles className="text-pink-500 w-5 h-5" />
          </div>
          <span className="font-extrabold text-2xl tracking-tighter text-slate-800">Fiti.</span>
        </div>

        <div className="flex gap-8">
          {navLinks.map((link) => (
            <Link 
              key={link.path} 
              href={link.path}
              className={`text-sm font-bold transition-colors ${
                pathname === link.path ? 'text-pink-500' : 'text-slate-400 hover:text-slate-600'
              }`}
            >
              {link.name}
            </Link>
          ))}
        </div>

        <div>
          {isLoggedIn ? (
            <button onClick={handleLogout} className="premium-button-secondary px-6 py-2 rounded-2xl text-sm">
              Logout
            </button>
          ) : (
            <button onClick={() => setIsLoginOpen(true)} className="premium-button-primary px-6 py-2 rounded-2xl text-sm">
              Sign In
            </button>
          )}
        </div>
      </nav>

      {/* --- Mobile: Bottom Tab Bar --- */}
      <nav className="bottom-tab-bar">
        {navLinks.map((link) => {
          const isActive = pathname === link.path;
          const Icon = link.icon;
          return (
            <Link 
              key={link.path} 
              href={link.path}
              className={`flex flex-col items-center gap-1 p-2 transition-all ${
                isActive ? 'text-pink-500 scale-110' : 'text-slate-400 hover:text-slate-600'
              }`}
            >
              <Icon className={`w-6 h-6 ${isActive ? 'fill-pink-100' : ''}`} />
              <span className="text-[10px] font-bold">{link.name}</span>
            </Link>
          );
        })}
        <button 
          onClick={() => isLoggedIn ? handleLogout() : setIsLoginOpen(true)}
          className={`flex flex-col items-center gap-1 p-2 transition-all text-slate-400 hover:text-slate-600`}
        >
          <UserIcon className="w-6 h-6" />
          <span className="text-[10px] font-bold">{isLoggedIn ? 'Logout' : 'Login'}</span>
        </button>
      </nav>

      <LoginModal 
        isOpen={isLoginOpen} 
        onClose={() => setIsLoginOpen(false)} 
        onLoginSuccess={() => setIsLoggedIn(true)}
      />
    </>
  );
}