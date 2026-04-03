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

  setImages: (person, garment) => set(() => {
    const state: Partial<TryOnState> = { personImage: person, garmentImage: garment };
    if (person) state.personPreview = URL.createObjectURL(person);
    if (garment) state.garmentPreview = URL.createObjectURL(garment);
    return state;
  }),
  
  startProcessing: (jobId) => set({ step: 'processing', jobId, error: null, progressPct: 0, progressStatus: '준비 중...' }),
  
  updateProgress: (status, pct) => set({ progressStatus: status, progressPct: pct }),
  
  setResult: (url) => set({ step: 'result', resultUrl: url, progressPct: 100 }),
  
  setError: (error) => set({ step: 'upload', error, jobId: null }),
  
  reset: () => set({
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
  }),
}));
