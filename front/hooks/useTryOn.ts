import { useTryOnStore } from '@/store/tryonStore';
import imageCompression from 'browser-image-compression';

export function useTryOn() {
  const { 
    personImage, 
    garmentImage, 
    startProcessing, 
    updateProgress, 
    setResult, 
    setError 
  } = useTryOnStore();

  const compressImage = async (file: File) => {
    const options = {
      maxSizeMB: 1,
      maxWidthOrHeight: 1024,
      useWebWorker: true,
    };
    try {
      return await imageCompression(file, options);
    } catch (error) {
      console.error('Image compression failed:', error);
      return file; 
    }
  };

  const submitJob = async () => {
    if (!personImage || !garmentImage) {
      setError('이미지를 모두 등록해주세요.');
      return;
    }

    try {
      const compressedPerson = await compressImage(personImage);
      const compressedGarment = await compressImage(garmentImage);

      const formData = new FormData();
      formData.append('person_image', compressedPerson);
      formData.append('garment_image', compressedGarment);

      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      const token = localStorage.getItem('fiti_access_token');
      
      const headers: HeadersInit = {};
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }

      const res = await fetch(`${apiUrl}/api/v1/tryon/`, {
        method: 'POST',
        headers,
        body: formData,
      });

      if (!res.ok) {
        const errData = await res.json();
        if (res.status === 401) {
          throw new Error('로그인이 필요하거나 토큰이 만료되었습니다. 다시 로그인해주세요.');
        }
        throw new Error(errData.detail?.message || errData.message || '피팅 작업 생성에 실패했습니다.');
      }

      const data = await res.json();
      startProcessing(data.job_id);

      connectSSE(data.job_id);

    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('피팅 요청 중 알 수 없는 오류가 발생했습니다.');
      }
    }
  };

  const connectSSE = (jobId: string) => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    const token = localStorage.getItem('fiti_access_token');
    const eventSource = new EventSource(`${apiUrl}/api/v1/tryon/${jobId}/stream?token=${token}`);

    eventSource.onmessage = (e: MessageEvent) => {
      if (e.data === '') return; 
    };

    eventSource.addEventListener('progress', (e: MessageEvent) => {
      const data = JSON.parse(e.data);
      updateProgress(getKoreanStatus(data.step), data.pct);
    });

    eventSource.addEventListener('done', (e: MessageEvent) => {
      const data = JSON.parse(e.data);
      setResult(data.result_url || data.result_image_path);
      eventSource.close();
    });

    eventSource.addEventListener('error', (e: Event) => {
      if (e instanceof MessageEvent) {
         try {
           const data = JSON.parse(e.data);
           setError(data.error || '서버 오류가 발생했습니다.');
         } catch {
           setError('연결이 끊어졌습니다.');
         }
      } else {
         setError('서버 연결 중 오류가 발생했습니다.');
      }
      eventSource.close();
    });
  };

  const getKoreanStatus = (step: string) => {
    const statusMap: Record<string, string> = {
      'input_validation': '이미지 분석 중...',
      'preprocessing': '인체 구조 파악 중...',
      'kolors_inference': '가상 피팅 진행 중...',
      'postprocessing': '얼굴 화질 복원 중...',
      'completed': '완료 중...',
      'retrying': '일시적 오류로 재시도 중...'
    };
    return statusMap[step] || '처리 중...';
  };

  return { submitJob };
}