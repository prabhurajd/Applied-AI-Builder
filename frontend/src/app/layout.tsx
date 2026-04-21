import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "DDR Generator — Inspection + Thermal → Diagnostic Report",
  description:
    "Convert raw site inspection and thermal scan PDFs into a structured, client-ready Detailed Diagnostic Report.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={inter.variable}>
      <body>
        <div className="noise" aria-hidden />
        <div className="relative z-10">{children}</div>
      </body>
    </html>
  );
}
