import type { Metadata } from "next";
import Account from "@/components/Account";
import AuthPage from "@/components/AuthPage";

export const metadata: Metadata = { title: "Mon compte", robots: { index: false } };

export default function Page() {
  return (
    <AuthPage plain title="Mon compte" intro="Ton email n'est jamais montré aux autres ; seul ton pseudo l'est.">
      <Account />
    </AuthPage>
  );
}
