import React from "react";
import type { GetServerSidePropsContext } from "next";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { DeactivatedAccount } from "ui/src/components/DeactivatedAccount";
import { useEnvContext } from "@/context/EnvContext";

export async function getServerSideProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

type DeactivatedAccountPageProps = Readonly<Awaited<ReturnType<typeof getServerSideProps>>["props"]>;
export default function DeactivatedAccountPage(_props: DeactivatedAccountPageProps) {
  const { env } = useEnvContext();
  return <DeactivatedAccount feedbackUrl={env.feedbackUrl} imgSrc="/images/deactivated-account.png" />;
}
