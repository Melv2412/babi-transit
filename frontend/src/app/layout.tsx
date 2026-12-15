import type { Metadata, Viewport } from "next";
import { Geist } from "next/font/google";
import NetworkStatus from "@/components/NetworkStatus";
import ServiceWorker from "@/components/ServiceWorker";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "Babi Transit : gbaka et woro-woro à Abidjan", template: "%s · Babi Transit" },
  description: "Trouve ton trajet en gbaka et en woro-woro à Abidjan : lignes, arrêts, attentes et temps estimés.",
  applicationName: "Babi Transit",
  metadataBase: new URL(process.env.SITE_URL ?? "https://babi-transit.vercel.app"),
  openGraph: { siteName: "Babi Transit", locale: "fr_FR", type: "website", images: ["/icon-512.png"] },
  appleWebApp: { capable: true, title: "Babi Transit", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: "#ea580c",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="fr" className={`${geistSans.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col bg-stone-50 text-stone-900">
        {children}
        <NetworkStatus />
        <ServiceWorker />
      </body>
    </html>
  );
}
