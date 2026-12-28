import React from "react";
import type { GetServerSidePropsContext } from "next";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { UserPermissionChoice } from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { SpaceEditor } from "@lib/units/[id]/spaces/[pk]/SpaceEditor";

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
export default function Page({ spacePk, unitPk }: PageProps): React.ReactElement {
  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanManageReservationUnits}>
      <SpaceEditor space={spacePk} unit={unitPk} />
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ locale, query }: GetServerSidePropsContext) {
  const unitPk = toNumber(ignoreMaybeArray(query.id));
  const spacePk = toNumber(ignoreMaybeArray(query.pk));

  if (unitPk == null || unitPk <= 0 || spacePk == null || spacePk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }
  return {
    props: {
      unitPk,
      spacePk,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}
