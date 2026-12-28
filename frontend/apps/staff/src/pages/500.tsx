import React from "react";
import type { GetServerSidePropsContext } from "next";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { ErrorContainer } from "ui/src/components";
import { useEnvContext } from "@/context/EnvContext";
import { PUBLIC_URL } from "@/modules/const";

/// Next does not allow getServerSideProps in 500.tsx, so all props come from the build.
export async function getStaticProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

function Page500(): React.ReactElement {
  const { env } = useEnvContext();
  return (
    <ErrorContainer statusCode={500} feedbackUrl={env.feedbackUrl} imgSrc={`${PUBLIC_URL}/images/500-error.png`} />
  );
}

export default Page500;
