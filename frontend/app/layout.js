import { Bricolage_Grotesque, Figtree } from "next/font/google";
import "./globals.css";
import Nav from "./components/Nav";
import { AuthProvider } from "./lib/auth";

const display = Bricolage_Grotesque({
  subsets: ["latin"],
  weight: ["600", "700", "800"],
  variable: "--f-display",
  display: "swap",
});
const body = Figtree({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--f-body",
  display: "swap",
});

export const metadata = {
  title: "KopiKu: warkop dan kafe terdekat di Aceh",
  description: "Cari warkop dan kafe di Banda Aceh dan Aceh Besar berdasarkan jarak, fasilitas, harga, dan rating.",
};

export const viewport = { themeColor: "#123d39", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }) {
  return (
    <html lang="id" className={`${display.variable} ${body.variable}`}>
      <body>
        <AuthProvider>
          <Nav />
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
