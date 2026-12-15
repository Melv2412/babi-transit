import type { Metadata } from "next";
import { Suspense } from "react";
import AuthForm from "@/components/AuthForm";
import AuthPage from "@/components/AuthPage";

export const metadata: Metadata = { title: "Créer un compte", robots: { index: false } };

export default function Page() {
  return (
    <AuthPage title="Créer un compte" intro="Ton compte te permet de signaler les prix et les erreurs, pour aider les autres passagers.">
      <Suspense>
        <AuthForm mode="register" />
      </Suspense>
    </AuthPage>
  );
}
