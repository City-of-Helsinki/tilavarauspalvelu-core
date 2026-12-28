import React from "react";
import type { GetServerSidePropsContext } from "next";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { H1 } from "ui/src/styled";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { Filters, UnitsDataLoader } from "@/components/units";

type PageProps = Readonly<Awaited<ReturnType<typeof getServerSideProps>>["props"]>;
export default function Page(_props: PageProps): React.ReactElement {
  const { t } = useTranslation();

  return (
    <AuthorizationChecker>
      <div>
        <H1 $marginTop="l">{t("myUnits:heading")}</H1>
        <p>{t("myUnits:description")}</p>
      </div>
      <Filters />
      <UnitsDataLoader isMyUnits />
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}
