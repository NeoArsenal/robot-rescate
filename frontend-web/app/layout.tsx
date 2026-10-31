import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Sistema de Exploración y Triaje Acústico-Visual | Robot USAR",
  description: "Panel de control y telemetría de robot de rescate en espacios confinados",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es" className="h-full antialiased">
      <body className="min-h-full flex flex-col font-sans bg-neutral-950 text-white">
        {children}
      </body>
    </html>
  );
}
