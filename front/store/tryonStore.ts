import { create } from 'zustand';

export type Step = 'upload' | 'processing' | 'result';

interface TryOnState {
  step: Step;
  personImage: File | null;
  garmentImage: File | null;
  personPreview: string | null;
  garmentPreview: string | null;
  
  // API 관련 상태
  jobId: string | null;
  progressStatus: string;
  progressPct: number;
  resultUrl: string | null;
  error: string | null;

  // Actions
  setImages: (person: File | null, garment: File | null) => void;
  startProcessing: (jobId: string) => void;
  updateProgress: (status: string, pct: number) => void;
  setResult: (url: string) => void;
  setError: (error: string) => void;
  reset: () => void;
}

export const useTryOnStore = create<TryOnState>((set) => ({
  step: 'upload',
  personImage: null,
  garmentImage: null,
  personPreview: null,
  garmentPreview: null,
  
  jobId: null,
  progressStatus: '대기 중...',
  progressPct: 0,
  resultUrl: null,
  error: null,

  setImages: (person, garment) => set((state) => {
    const nextState: Partial<TryOnState> = { personImage: person, garmentImage: garment };
    
    // 1. 내 모습(Person) 처리
    if (person !== state.personImage) {
      if (state.personPreview) URL.revokeObjectURL(state.personPreview);
      nextState.personPreview = person ? URL.createObjectURL(person) : null;
    } else {
      nextState.personPreview = state.personPreview;
    }

    // 2. 옷 사진(Garment) 처리
    if (garment !== state.garmentImage) {
      if (state.garmentPreview) URL.revokeObjectURL(state.garmentPreview);
      nextState.garmentPreview = garment ? URL.createObjectURL(garment) : null;
    } else {
      nextState.garmentPreview = state.garmentPreview;
    }

    return nextState;
  }),
  
  startProcessing: (jobId) => set({ step: 'processing', jobId, error: null, progressPct: 0, progressStatus: '준비 중...' }),
  
  updateProgress: (status, pct) => set({ progressStatus: status, progressPct: pct }),
  
  setResult: (url) => set({ step: 'result', resultUrl: url, progressPct: 100 }),
  
  setError: (error) => set({ step: 'upload', error, jobId: null }),
  
  reset: () => set((state) => {
    if (state.personPreview) URL.revokeObjectURL(state.personPreview);
    if (state.garmentPreview) URL.revokeObjectURL(state.garmentPreview);

    return {
      step: 'upload',
      personImage: null,
      garmentImage: null,
      personPreview: null,
      garmentPreview: null,
      jobId: null,
      progressStatus: '대기 중...',
      progressPct: 0,
      resultUrl: null,
      error: null,
    };
  }),
}));
