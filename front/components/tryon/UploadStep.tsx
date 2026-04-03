'use client';

import { useTryOnStore } from '@/store/tryonStore';
import { useTryOn } from '@/hooks/useTryOn';
import { X, Plus, Lock } from 'lucide-react';
import { useRef, useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import LoginModal from '@/components/common/LoginModal';

/**
 * 💻 [2026-04-03] Developer Fix: Visibility & Auth Integrity
 * PC 브라우저 환경에서 하단 버튼이 잘리는 현상을 레이아웃 구조 개선으로 해결했습니다.
 * 피팅 시작 전 인증 상태를 선제적으로 검사하여 세션 실패를 방지합니다.
 */
export default function UploadStep() {
  const { personImage, garmentImage, personPreview, garmentPreview, setImages, error, setError } = useTryOnStore();
  const { submitJob } = useTryOn();
  
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [isLoginModalOpen, setIsLoginModalOpen] = useState(false);
  const personInputRef = useRef<HTMLInputElement>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const token = localStorage.getItem('fiti_access_token');
    setIsLoggedIn(!!token);
  }, []);

  const handleFileChange = (type: 'person' | 'garment') => (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (type === 'person') setImages(file, garmentImage);
    else setImages(personImage, file);
  };

  const handleStartFitting = async () => {
    if (!isLoggedIn) {
      setError("피팅 스튜디오를 이용하시려면 로그인이 필요합니다.");
      setIsLoginModalOpen(true);
      return;
    }
    
    if (!personImage || !garmentImage) {
      setError("이미지를 모두 업로드해 주세요.");
      return;
    }

    submitJob();
  };

  const ImageUploader = ({ 
    type, 
    preview, 
    inputRef,
    title,
    desc
  }: { 
    type: 'person' | 'garment', 
    preview: string | null, 
    inputRef: React.RefObject<HTMLInputElement | null>,
    title: string,
    desc: string
  }) => (
    <div className="flex flex-col gap-4">
      <div 
        onClick={() => !preview && inputRef.current?.click()}
        className={`relative aspect-[3/4.5] w-full rounded-[28px] transition-all duration-500 ease-out group
          ${preview 
            ? 'shadow-[0_20px_40px_rgba(0,0,0,0.05)] ring-1 ring-black/5' 
            : 'border border-dashed border-neutral-200 bg-neutral-50/50 cursor-pointer hover:bg-neutral-100'}`}
      >
        {preview ? (
          <motion.div 
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="w-full h-full relative rounded-[28px] overflow-hidden"
          >
            <img src={preview} alt={title} className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-105" />
            <div className="absolute inset-0 bg-gradient-to-t from-black/20 to-transparent pointer-events-none" />
            <button 
              onClick={(e) => {
                e.stopPropagation();
                if (type === 'person') setImages(null, garmentImage);
                else setImages(personImage, null);
                if (inputRef.current) inputRef.current.value = '';
              }}
              className="absolute top-4 right-4 p-2.5 bg-white/40 backdrop-blur-2xl rounded-full text-white border border-white/40 hover:bg-white/60 transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </motion.div>
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-neutral-400 gap-4">
            <div className="w-14 h-14 rounded-3xl bg-white shadow-sm flex items-center justify-center text-neutral-300 group-hover:scale-110 transition-all duration-500">
              <Plus className="w-6 h-6" />
            </div>
            <div className="flex flex-col items-center">
              <span className="text-xs font-black tracking-tight text-black mb-1">{title}</span>
              <span className="text-[10px] text-neutral-400 font-bold uppercase tracking-wider">{desc}</span>
            </div>
          </div>
        )}
        
        <input 
          ref={inputRef}
          type="file" 
          accept="image/*"
          className="hidden"
          onChange={handleFileChange(type)}
        />
      </div>
    </div>
  );

  return (
    <div className="flex flex-col h-full bg-white relative overflow-hidden">
      {/* 💻 [2026-04-03] Developer Fix: 하단 버튼 가시성 확보를 위한 스크롤 영역 최적화 */}
      <div className="flex-1 overflow-y-auto px-8 pt-16 pb-44 custom-scrollbar h-full">
        <header className="mb-14">
          <div className="status-tag w-fit mb-5">Step 01</div>
          <h2 className="text-[36px] font-black tracking-tight text-black leading-[1.1] mb-6">
            스튜디오<br />촬영 시작.
          </h2>
          <p className="text-[15px] text-neutral-400 font-medium leading-relaxed max-w-[240px]">
            최고의 AI 피팅을 위해 밝은 곳에서<br /> 정면 사진을 준비해 주세요.
          </p>
        </header>

        {error && (
          <motion.div 
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-10 p-5 bg-red-50 text-red-600 rounded-[24px] text-[13px] font-bold border border-red-100 flex items-center gap-4"
          >
            <div className="w-2 h-2 rounded-full bg-red-600 animate-pulse" />
            <span className="flex-1">{error}</span>
          </motion.div>
        )}

        <div className="grid grid-cols-2 gap-5">
          <ImageUploader 
            type="person" 
            preview={personPreview} 
            inputRef={personInputRef}
            title="나의 모습"
            desc="Frontal View"
          />
          <ImageUploader 
            type="garment" 
            preview={garmentPreview} 
            inputRef={garmentInputRef}
            title="오늘의 옷"
            desc="Clean Garment"
          />
        </div>
      </div>

      {/* 🎨 [2026-04-03] UX Curator Fix: PC/모바일 하단 버튼 가시성 통합 
          Fixed가 아닌 Absolute 하단 배치를 통해 컨테이너 내에서의 정합성 유지
      */}
      <div className="absolute bottom-0 left-0 right-0 p-8 bg-gradient-to-t from-white via-white/95 to-transparent pt-12 z-20">
        <button 
          onClick={handleStartFitting}
          disabled={!personImage || !garmentImage}
          className="premium-button premium-button-primary w-full py-6 text-lg tracking-tight gap-3"
        >
          {!isLoggedIn && <Lock className="w-5 h-5 opacity-40" />}
          <span className="font-bold">
            {isLoggedIn ? "AI 피팅 분석 시작" : "로그인 후 시작하기"}
          </span>
        </button>
      </div>

      <LoginModal 
        isOpen={isLoginModalOpen} 
        onClose={() => setIsLoginModalOpen(false)} 
        onLoginSuccess={() => setIsLoggedIn(true)}
      />
    </div>
  );
}
