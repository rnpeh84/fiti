import type { Metadata } from "next";
import { Nunito } from "next/font/google";
import "./globals.css";
import Navigation from "@/components/common/Navigation";

const nunito = Nunito({ subsets: ["latin"], variable: "--font-nunito" });

export const metadata: Metadata = {
  title: "FITI - Soft & Playful Try-On",
  description: "감성적인 AI 가상 피팅 스튜디오",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko" className={nunito.variable}>
      <body className="antialiased min-h-screen overflow-x-hidden flex flex-col">
        {/* Responsive Navigation Component */}
        <Navigation />

        {/* Main Content Area */}
        <main className="main-content flex-1 w-full max-w-7xl mx-auto px-6 lg:px-12 relative">
          {/* Soft background decor */}
          <div className="absolute top-[-10%] left-[-10%] w-[50vw] h-[50vw] bg-pink-300/10 blur-[120px] rounded-full pointer-events-none -z-10" />
          <div className="absolute bottom-[-10%] right-[-10%] w-[40vw] h-[40vw] bg-blue-300/10 blur-[100px] rounded-full pointer-events-none -z-10" />
          
          {children}
        </main>
      </body>
    </html>
  );
}