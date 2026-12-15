import Image from "next/image";
import Link from "next/link";

/** Le gbaka du logo et le nom aux couleurs du logo (rouge « Babi », vert « Transit »), lien vers l'accueil. */
export default function Logo({ size = "md" }: { size?: "sm" | "md" }) {
  const big = size === "md";
  return (
    <Link href="/" aria-label="Babi Transit, accueil" className="inline-flex items-center gap-2 self-start">
      <Image src="/logo/bus.png" alt="" width={199} height={160} priority={big} className={big ? "h-9 w-auto" : "h-6 w-auto"} />
      <span className={`font-black uppercase tracking-tight ${big ? "text-xl" : "text-base"}`}>
        <span className="text-[#a82a14]">Babi</span> <span className="text-[#0f482f]">Transit</span>
      </span>
    </Link>
  );
}
