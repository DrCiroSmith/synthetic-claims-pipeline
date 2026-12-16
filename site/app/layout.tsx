import type { Metadata } from "next";
import { Fraunces, Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { asset } from "@/components/asset";

const fraunces = Fraunces({ subsets: ["latin"], variable: "--font-fraunces", axes: ["opsz", "SOFT"] });
const geist = Geist({ subsets: ["latin"], variable: "--font-geist" });
const geistMono = Geist_Mono({ subsets: ["latin"], variable: "--font-geist-mono" });

export const metadata: Metadata = {
  title: "Synthetic Healthcare Claims Pipeline",
  description:
    "An end to end healthcare claims pipeline on synthetic data: MinIO, PostgreSQL, dbt and Airflow, tested at every layer.",
  openGraph: {
    title: "Synthetic Healthcare Claims Pipeline",
    description: "Messy claims in. Reconciled gold out. Tested at every layer.",
    images: [{ url: asset("/media/og.jpg"), width: 1200, height: 627 }],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${fraunces.variable} ${geist.variable} ${geistMono.variable}`}>
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:bg-ink focus:px-4 focus:py-2 focus:text-cream"
        >
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}
