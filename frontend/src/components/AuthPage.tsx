import Image from "next/image";
import SiteHeader from "@/components/SiteHeader";

/** Cadre commun des pages de compte. */
export default function AuthPage({
  title,
  intro,
  plain,
  children,
}: {
  title: string;
  intro: string;
  /** Sans logo centré (la page du compte a son propre en-tête). */
  plain?: boolean;
  children: React.ReactNode;
}) {
  return (
    <main className="mx-auto flex w-full max-w-md flex-1 flex-col gap-5 px-4 py-4 sm:py-6">
      <SiteHeader />
      {plain ? (
        <h1 className="sr-only">{title}</h1>
      ) : (
        <div className="flex flex-col items-center gap-2 text-center">
          <Image src="/logo/babi-transit-logo.png" alt="" width={160} height={160} priority className="size-36" />
          <h1 className="text-3xl font-extrabold">{title}</h1>
          <p className="text-sm text-stone-600">{intro}</p>
        </div>
      )}
      {children}
    </main>
  );
}
