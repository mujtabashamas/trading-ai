import { Plus_Jakarta_Sans, DM_Mono } from "next/font/google";
import "./globals.css";
import Providers from "./components/Providers";

const jakartaSans = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  display: "swap",
  variable: "--nf-jakarta",
});

const dmMono = DM_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  display: "swap",
  variable: "--nf-mono",
});

const generalSans = { variable: "" };

export const metadata = {
  title: "Acme Market Desk",
  description: "Gold and ZEC market research and paper-trading workspace",
  icons: { icon: "/brand-mark.svg", apple: "/apple-icon.svg" },
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`dark ${jakartaSans.variable} ${dmMono.variable} ${generalSans.variable}`}>
      <body className="antialiased font-body bg-[var(--bg-page)] text-[#f3f5f7] min-h-screen">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
