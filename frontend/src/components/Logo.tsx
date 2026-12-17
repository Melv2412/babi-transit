import Image from "next/image";
import Link from "next/link";

/** Le gbaka du logo et le nom aux couleurs du logo (rouge « Babi », vert « Transit »), lien vers l'accueil. */
export default function Logo({ size = "md" }: { size?: "sm" | "md" }) {
  const big = size === "md";
  return (
    <Link href="/" aria-label="Babi Transit, accueil" className="inline-flex min-h-11 items-center gap-2 rounded-xl">
      <Image src="/logo/bus.png" alt="" width={199} height={160} priority className={big ? "h-10 w-auto" : "h-8 w-auto"} />
      <span className={`font-titre leading-none font-extrabold tracking-wide uppercase ${big ? "text-xl" : "text-lg"}`}>
        <span className="text-[#a82a14]">Babi</span> <span className="text-leaf-700">Transit</span>
      </span>
      <span className="rounded-full border border-brand-300 bg-brand-50 px-2 py-0.5 text-[0.7rem] leading-none font-bold tracking-wide text-brand-800 uppercase">
        Bêta
      </span>
    </Link>
  );
}
