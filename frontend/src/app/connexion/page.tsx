import type { Metadata } from "next";
import { Suspense } from "react";
import AuthForm from "@/components/AuthForm";
import AuthPage from "@/components/AuthPage";

export const metadata: Metadata = { title: "Connexion", robots: { index: false } };

export default function Page() {
  return (
    <AuthPage title="Connexion" intro="Pas besoin de compte pour chercher un trajet. Il en faut un pour signaler un prix ou une erreur.">
      <Suspense>
        <AuthForm mode="login" />
      </Suspense>
    </AuthPage>
  );
}
