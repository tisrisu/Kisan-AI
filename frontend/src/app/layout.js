import "./globals.css";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import DemoGate from "./components/DemoGate";
import { LanguageProvider } from "@/lib/LanguageProvider";

export const metadata = {
  title: "KisanAI – crop disease check",
  description:
    "Name common diseases of rice, wheat and potato from a photo of a leaf, with treatment and prevention steps. In English, Hindi, Telugu and Tamil.",
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#1f4225",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <LanguageProvider>
          <Navbar />
          <main><DemoGate>{children}</DemoGate></main>
          <Footer />
        </LanguageProvider>
      </body>
    </html>
  );
}
