import "./style.css";
import "./profile/profile.css";
import { Cormorant_Garamond, Inter } from "next/font/google";
import { Gate } from "./gate";

const editorial = Cormorant_Garamond({
  subsets: ["latin"], weight: ["500", "600"], display: "swap", variable: "--font-cormorant",
});
const interfaceText = Inter({
  subsets: ["latin"], weight: ["400", "500", "600"], display: "swap", variable: "--font-inter",
});

export const metadata = {
  title: process.env.NEXT_PUBLIC_APP_NAME || "Talla",
  icons: { icon: "/brand/icon.png", apple: "/brand/icon.png" },
};

export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="en" className={`${editorial.variable} ${interfaceText.variable}`}>
    <body><Gate>{children}</Gate></body>
  </html>;
}
