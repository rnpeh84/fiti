import type { Metadata } from "next";
import { Inter } from "next/font/google"; // 🎨 UX 리뉴얼: 프리미엄 폰트 Inter 도입
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "FITI - Virtual Try-On",
  description: "완벽한 핏을 위한 AI 가상 피팅 서비스",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko" className={inter.variable}>
      <body className="antialiased bg-[#f4f4f7] text-black select-none min-h-screen overflow-x-hidden">
        {/* 🎨 [2026-04-03] UX Curator: Adaptive Shell V3.2 (Visibility Fix)
            PC: 콘텐츠가 절대 잘리지 않는 유연한 구조
            Mobile: 네이티브 앱 같은 전체 화면
        */}
        <main className="min-h-screen w-full flex flex-col lg:flex-row items-stretch">
          
          {/* Brand Side (PC Only) */}
          <aside className="hidden lg:flex lg:flex-1 flex-col justify-between p-24 bg-black text-white relative overflow-hidden sticky top-0 h-screen">
             <div className="absolute top-[-10%] right-[-10%] w-[70%] h-[70%] bg-blue-600/20 blur-[140px] rounded-full pointer-events-none" />
             
             <div className="relative z-10">
                <div className="flex items-center gap-3 mb-24">
                   <div className="w-10 h-10 bg-white rounded-xl flex items-center justify-center">
                      <Sparkles className="text-black w-5 h-5" />
                   </div>
                   <span className="font-bold text-xl tracking-tighter uppercase">Fiti.</span>
                </div>
                
                <h1 className="text-[84px] font-black tracking-tight leading-[0.95] mb-10">
                   Virtual<br />
                   Reality<br />
                   <span className="text-neutral-700">Perfect.</span>
                </h1>
                
                <p className="text-lg text-neutral-400 font-medium leading-relaxed max-w-sm">
                   장소에 구애받지 않는 완벽한 피팅 스튜디오.<br />
                   단 한 장의 사진으로 당신의 스타일을 확인하세요.
                </p>
             </div>

             <div className="relative z-10 flex items-center gap-6 text-[10px] font-black tracking-[0.2em] uppercase text-neutral-600">
                <span>Seoul, Korea</span>
                <div className="w-1 h-1 rounded-full bg-neutral-800" />
                <span>© 2026 FITI Studio</span>
             </div>
          </aside>

          {/* Main Interaction Side (PC & Mobile) */}
          <section className="flex-1 lg:flex-[1.2] xl:flex-[1.5] flex justify-center items-center bg-white lg:bg-[#f4f4f7] py-10">
             <div className="w-full max-w-[430px] min-h-screen lg:min-h-0 lg:h-auto lg:aspect-[9/19] lg:max-h-[90vh] bg-white lg:rounded-[48px] lg:shadow-[0_40px_100px_rgba(0,0,0,0.08)] relative flex flex-col border-none lg:border-[1px] lg:border-black/5 ring-0 lg:ring-1 lg:ring-black/5 overflow-hidden">
                {children}
             </div>
          </section>

        </main>
      </body>
    </html>
  );
}

// 🎨 Lucide-React의 Sparkles 아이콘을 사용하기 위해 임포트가 필요합니다.
import { Sparkles } from "lucide-react";
