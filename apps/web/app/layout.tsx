import "./style.css";
import { Gate } from "./gate";

export const metadata = {
  title: process.env.NEXT_PUBLIC_APP_NAME || "Talla",
  icons: { icon: "/brand/icon.png", apple: "/brand/icon.png" },
};

export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="en"><body><Gate>{children}</Gate></body></html>;
}
