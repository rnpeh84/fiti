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
      return file; // 실패 시 원본 반환
    }
  };

  const submitJob = async () => {
    if (!personImage || !garmentImage) {
      setError('이미지를 모두 등록해주세요.');
      return;
    }

    try {
      // 1. 클라이언트 사이드 리사이즈/압축
      const compressedPerson = await compressImage(personImage);
      const compressedGarment = await compressImage(garmentImage);

      const formData = new FormData();
      formData.append('person_image', compressedPerson);
      formData.append('garment_image', compressedGarment);

      // 2. Job 생성 요청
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
        // 🚨 QA 지적사항 해결: 401 에러(인증 실패) 처리 명확화
        if (res.status === 401) {
          throw new Error('로그인이 필요하거나 토큰이 만료되었습니다. 다시 로그인해주세요.');
        }
        throw new Error(errData.message || '피팅 작업 생성에 실패했습니다.');
      }

      const data = await res.json();
      startProcessing(data.job_id);

      // 3. SSE 스트리밍 연결
      connectSSE(data.job_id);

    } catch (err: any) {
      setError(err.message || '알 수 없는 오류가 발생했습니다.');
    }
  };

  const connectSSE = (jobId: string) => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    const eventSource = new EventSource(`${apiUrl}/api/v1/tryon/${jobId}/stream?token=dev`);

    eventSource.onmessage = (e) => {
      // heartbeat
      if (e.data === '') return; 
    };

    eventSource.addEventListener('progress', (e) => {
      const data = JSON.parse(e.data);
      updateProgress(getKoreanStatus(data.step), data.pct);
    });

    eventSource.addEventListener('done', (e) => {
      const data = JSON.parse(e.data);
      setResult(data.result_url || data.result_image_path);
      eventSource.close();
    });

    eventSource.addEventListener('error', (e) => {
      // EventSource 기본 에러와 서버 전송 에러 분기
      try {
        const data = JSON.parse((e as any).data);
        setError(data.error || '서버 오류가 발생했습니다.');
      } catch {
        setError('연결이 끊어졌습니다.');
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
