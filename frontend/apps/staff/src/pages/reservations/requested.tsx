import React, { useEffect, useMemo } from "react";
import type { GetServerSidePropsContext } from "next";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useSearchParams } from "next/navigation";
import { formatDate } from "ui/src/modules/date-utils";
import { H1, HR } from "ui/src/styled";
import { ReservationStateChoice } from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import { Filters, ReservationsDataLoader } from "@lib/reservations";

const defaultStateList = [
  ReservationStateChoice.Denied,
  ReservationStateChoice.Confirmed,
  ReservationStateChoice.RequiresHandling,
];

export default function RequestedListingPage(_props: RequestedListingPageProps) {
  const { t } = useTranslation();

  const today = useMemo(() => new Date(), []);
  const params = useSearchParams();
  const setParams = useSetSearchParams();
  useEffect(() => {
    if (params.size === 0) {
      const newSearchParams = new URLSearchParams(params);
      newSearchParams.set("dateGte", formatDate(today));
      for (const state of defaultStateList) {
        newSearchParams.append("state", state);
      }
      void setParams(newSearchParams);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only on page load
  }, []);

  const defaultFilterList = [
    {
      key: "dateGte",
      value: formatDate(today),
    },
    {
      key: "state",
      value: defaultStateList,
    },
  ];

  return (
    <AuthorizationChecker>
      <div>
        <H1 $marginTop="l">{t("reservation:listHeading")}</H1>
        <p>{t("reservation:listDescription")}</p>
      </div>
      <Filters
        defaultFilters={defaultFilterList}
        clearButtonLabel={t("common:returnDefaults")}
        clearButtonAriaLabel={t("common:defaultTags")}
      />
      <HR />
      <ReservationsDataLoader />
    </AuthorizationChecker>
  );
}

type RequestedListingPageProps = Readonly<Awaited<ReturnType<typeof getServerSideProps>>["props"]>;

export async function getServerSideProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}
