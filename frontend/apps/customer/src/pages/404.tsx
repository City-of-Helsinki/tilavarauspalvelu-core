import React from "react";
import type { GetServerSidePropsContext } from "next";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { ErrorContainer } from "ui/src/components";
import { useEnvContext } from "@/context/EnvContext";

/// Next does not allow getServerSideProps in 404.tsx, so the props come from the build.
/// The environment variables of the runtime are not available here.
export async function getStaticProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

function Page404(): React.ReactElement {
  const { env } = useEnvContext();
  return <ErrorContainer statusCode={404} feedbackUrl={env.feedbackUrl} />;
}

export default Page404;
