import React from "react";
import type { GetServerSidePropsContext } from "next";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { UserPermissionChoice } from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { ResourceEditor } from "@lib/units/[id]/resources/[pk]/ResourceEditor";

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
export default function Page(props: PageProps): React.ReactElement {
  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanManageReservationUnits}>
      <ResourceEditor resourcePk={props.resourcePk} unitPk={props.unitPk} />
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ locale, query }: GetServerSidePropsContext) {
  const unitPk = toNumber(ignoreMaybeArray(query.id));
  const resourcePk = toNumber(ignoreMaybeArray(query.pk));

  if (unitPk == null || unitPk <= 0 || resourcePk == null || resourcePk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      unitPk,
      resourcePk,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}
