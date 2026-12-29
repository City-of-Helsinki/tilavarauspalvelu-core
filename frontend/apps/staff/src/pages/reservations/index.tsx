import React, { useEffect, useMemo } from "react";
import type { GetServerSidePropsContext } from "next";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useSearchParams } from "next/navigation";
import { formatDate } from "ui/src/modules/date-utils";
import { H1 } from "ui/src/styled";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import { Filters, ReservationsDataLoader } from "@lib/reservations";

export default function ListReservationsPage(): React.ReactElement {
  const { t } = useTranslation();

  const today = useMemo(() => new Date(), []);
  const params = useSearchParams();
  const setParams = useSetSearchParams();
  useEffect(() => {
    if (params.size === 0) {
      const newSearchParams = new URLSearchParams(params);
      newSearchParams.set("dateGte", formatDate(today));
      void setParams(newSearchParams);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only on page load
  }, []);

  const defaultFilterList = [
    {
      key: "dateGte",
      value: formatDate(today),
    },
  ];

  return (
    <AuthorizationChecker>
      <div>
        <H1 $marginTop="l">{t("reservation:allListHeading")}</H1>
        <p>{t("reservation:allListDescription")}</p>
      </div>
      <Filters
        defaultFilters={defaultFilterList}
        clearButtonLabel={t("common:returnDefaults")}
        clearButtonAriaLabel={t("common:defaultTags")}
      />
      <ReservationsDataLoader />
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
