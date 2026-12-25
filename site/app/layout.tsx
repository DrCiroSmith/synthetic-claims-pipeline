import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { asset } from "@/components/asset";

const sans = localFont({ src: "../fonts/InstrumentSans-latin.woff2", weight: "400 700", variable: "--font-sans", display: "swap" });

const description =
  "I built a pipeline that catches payment errors in healthcare claims and gets the total right. Synthetic data demonstration in Python, PostgreSQL and dbt.";

export const metadata: Metadata = {
  metadataBase: new URL("https://drcirosmith.github.io"),
  title: "Synthetic Healthcare Claims Pipeline",
  description,
  openGraph: {
    title: "Synthetic Healthcare Claims Pipeline",
    description,
    images: [{ url: asset("/media/og.jpg"), width: 1200, height: 627 }],
  },
};

export const viewport: Viewport = { themeColor: "#d3ded7" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={sans.variable}>
      <body>
        <a href="#main" className="skip">
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}
