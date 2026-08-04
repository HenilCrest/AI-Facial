import type { Metadata, Viewport } from "next";
import { Manrope, IBM_Plex_Mono } from "next/font/google";
import { Header } from "@/components/layout/Header";
import { Footer } from "@/components/layout/Footer";
import { PageContainer } from "@/components/layout/PageContainer";
import { ErrorBoundary } from "@/components/layout/ErrorBoundary";
import { ToastProvider } from "@/components/ui/ToastProvider";
import { SessionProvider } from "@/hooks/useSession";
import "@/styles/globals.css";

// Single display+body family (Manrope) plus a mono utility face reserved for
// measurements/data (percentiles, ratios) — the product's content is precise
// facial measurement, so numerals get a distinct, deliberate voice (TASK-4.5).
const manrope = Manrope({ subsets: ["latin"], variable: "--font-sans", display: "swap" });
const plexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "MyFace",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${manrope.variable} ${plexMono.variable}`} suppressHydrationWarning>
      <body suppressHydrationWarning>
        <ErrorBoundary>
          <ToastProvider>
            <SessionProvider>
              <div className="min-h-screen min-h-[100dvh] flex flex-col overflow-x-clip max-w-full">
                <Header />
                <PageContainer>{children}</PageContainer>
                <Footer />
              </div>
            </SessionProvider>
          </ToastProvider>
        </ErrorBoundary>
      </body>
    </html>
  );
}
