import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PLN NR Green Portfolio",
  description: "Manajemen portofolio ESG dan investasi energi terbarukan PT PLN Nusantara Renewables",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="id">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=PT+Sans:ital,wght@0,400;0,700;1,400;1,700&display=swap"
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
