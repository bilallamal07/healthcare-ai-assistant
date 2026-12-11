import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import Providers from "./providers";
import { THEME_INIT_SCRIPT } from "@/lib/theme";

// Inter — widely-used modern sans-serif with a tall x-height and strong on-screen
// legibility. Slashed-zero + tabular-nums (applied on <body>) keep clinical
// numerals unambiguous and aligned.
const fontSans = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "MedAssist",
  description: "Local Medical AI Workspace",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    // data-theme is the server default; the inline script below corrects it
    // from the user's saved preference before first paint, so React must not
    // treat the attribute mismatch as a hydration error.
    <html
      lang="en"
      data-theme="light"
      suppressHydrationWarning
      className={`${fontSans.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-full">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
