import React from "react";
import type { GetServerSidePropsContext } from "next";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { ErrorContainer } from "ui/src/components";
import { useEnvContext } from "@/context/EnvContext";
import { PUBLIC_URL } from "@/modules/const";

/// Next does not allow getServerSideProps in 404.tsx, so all props come from the build.
/// The page cannot use environment variables that are set at runtime.
export async function getStaticProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export default function Page404(): React.ReactElement {
  const { env } = useEnvContext();
  return (
    <ErrorContainer statusCode={404} feedbackUrl={env.feedbackUrl} imgSrc={`${PUBLIC_URL}/images/404-error.png`} />
  );
}
