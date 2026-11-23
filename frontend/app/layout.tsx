import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Folder Sorter",
  description: "Sort design projects into Year / Customer / Month folders",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
