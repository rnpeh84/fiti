'use client';

import { useTryOnStore } from '@/store/tryonStore';
import UploadStep from '@/components/tryon/UploadStep';
import ProgressStep from '@/components/tryon/ProgressStep';
import ResultStep from '@/components/tryon/ResultStep';

export default function TryOnPage() {
  const { step } = useTryOnStore();

  return (
    <div className="flex flex-col items-center justify-center w-full min-h-[60vh]">
      {/* Playful Step Indicator */}
      <div className="status-tag mb-8 flex items-center gap-2 shadow-sm">
        <span>{step === 'upload' ? 'STEP 1: 사진 업로드' : step === 'processing' ? 'STEP 2: AI 피팅 중' : 'STEP 3: 완벽한 핏'}</span>
      </div>

      {/* Main Content Area */}
      <div className="w-full max-w-4xl flex flex-col items-center">
        {step === 'upload' && <UploadStep />}
        {step === 'processing' && <ProgressStep />}
        {step === 'result' && <ResultStep />}
      </div>
    </div>
  );
}