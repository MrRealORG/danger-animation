import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Danger 7 Studio",
  description: "Direct a voxel short in a few lines, then adjust every channel. Projects render headlessly with the Danger Animation 7 engine.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
