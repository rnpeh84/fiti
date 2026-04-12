'use client';

import { useTryOnStore } from '@/store/tryonStore';
import { useTryOn } from '@/hooks/useTryOn';
import { X, Plus, Lock } from 'lucide-react';
import { useRef, useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import LoginModal from '@/components/common/LoginModal';

/**
 * 🎨 ImageUploader: 렌더링 중에 컴포넌트를 생성하지 않도록 외부로 분리
 */
interface ImageUploaderProps {
  preview: string | null;
  inputRef: React.RefObject<HTMLInputElement | null>;
  title: string;
  desc: string;
  onUpload: (file: File) => void;
  onClear: () => void;
}

const ImageUploader = ({ 
  preview, 
  inputRef,
  title,
  desc,
  onUpload,
  onClear
}: ImageUploaderProps) => (
  <div className="flex flex-col gap-3 w-full">
    <div 
      onClick={() => !preview && inputRef.current?.click()}
      className={`relative aspect-[3/4] w-full rounded-3xl transition-all duration-300 ease-out group overflow-hidden
        ${preview 
          ? 'shadow-md border border-pink-100' 
          : 'border-2 border-dashed border-pink-200 bg-pink-50/30 cursor-pointer hover:bg-pink-50 hover:border-pink-300'}`}
    >
      {preview ? (
        <motion.div 
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          className="w-full h-full relative"
        >
          <img src={preview} alt={title} className="w-full h-full object-cover" />
          <button 
            onClick={(e) => {
              e.stopPropagation();
              onClear();
              if (inputRef.current) inputRef.current.value = '';
            }}
            className="absolute top-3 right-3 p-2 bg-white/60 backdrop-blur-md rounded-full text-slate-600 hover:bg-white transition-colors shadow-sm"
          >
            <X className="w-4 h-4" />
          </button>
        </motion.div>
      ) : (
        <div className="absolute inset-0 flex flex-col items-center justify-center text-pink-300 gap-3">
          <div className="w-12 h-12 rounded-full bg-white shadow-sm flex items-center justify-center text-pink-400 group-hover:scale-110 transition-transform">
            <Plus className="w-6 h-6" />
          </div>
          <span className="text-sm font-bold text-slate-400">{desc}</span>
        </div>
      )}
      <input 
        ref={inputRef}
        type="file" 
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onUpload(file);
        }}
      />
    </div>
    <div className="text-center font-extrabold text-slate-600 tracking-wide">{title}</div>
  </div>
);

export default function UploadStep() {
  const { personImage, garmentImage, personPreview, garmentPreview, setImages, error, setError } = useTryOnStore();
  const { submitJob } = useTryOn();
  
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [isLoginModalOpen, setIsLoginModalOpen] = useState(false);
  const personInputRef = useRef<HTMLInputElement>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('fiti_access_token') : null;
    if (!!token !== isLoggedIn) {
      setTimeout(() => setIsLoggedIn(!!token), 0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleStartFitting = async () => {
    if (!isLoggedIn) {
      setError("피팅 스튜디오를 이용하시려면 먼저 로그인해주세요.");
      setIsLoginModalOpen(true);
      return;
    }
    
    if (!personImage || !garmentImage) {
      setError("이미지를 모두 업로드해 주세요.");
      return;
    }

    submitJob();
  };

  return (
    <div className="glass-card w-full p-8 flex flex-col items-center relative">
      <div className="text-center mb-8">
        <h2 className="text-3xl font-black text-slate-800 mb-2">사진을 올려주세요</h2>
        <p className="text-slate-500 font-medium">정면에서 찍은 내 모습과 입고 싶은 옷 사진이 필요해요.</p>
      </div>

      {error && (
        <div className="mb-6 p-4 w-full max-w-md bg-red-50 text-red-500 rounded-2xl text-sm font-bold border border-red-100 flex items-center justify-center gap-2 shadow-sm">
          <span>{error}</span>
        </div>
      )}

      <div className="flex flex-col sm:flex-row gap-6 w-full max-w-2xl mb-10">
        <ImageUploader 
          preview={personPreview} 
          inputRef={personInputRef}
          title="내 모습"
          desc="Tap to upload"
          onUpload={(file) => setImages(file, garmentImage)}
          onClear={() => setImages(null, garmentImage)}
        />
        <div className="hidden sm:flex items-center justify-center">
          <div className="w-10 h-10 rounded-full bg-pink-100 flex items-center justify-center text-pink-500 font-bold shadow-inner">
            +
          </div>
        </div>
        <ImageUploader 
          preview={garmentPreview} 
          inputRef={garmentInputRef}
          title="옷 사진"
          desc="Tap to upload"
          onUpload={(file) => setImages(personImage, file)}
          onClear={() => setImages(personImage, null)}
        />
      </div>

      <button 
        onClick={handleStartFitting}
        disabled={!personImage || !garmentImage}
        className="premium-button premium-button-primary w-full max-w-md py-5 text-lg gap-2"
      >
        {!isLoggedIn && <Lock className="w-5 h-5 opacity-50" />}
        <span>{isLoggedIn ? "마법 시작하기 ✨" : "로그인하고 시작하기"}</span>
      </button>

      <LoginModal 
        isOpen={isLoginModalOpen} 
        onClose={() => setIsLoginModalOpen(false)} 
        onLoginSuccess={() => setIsLoggedIn(true)}
      />
    </div>
  );
}