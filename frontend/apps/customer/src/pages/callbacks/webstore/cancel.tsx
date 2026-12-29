import React from "react";
import type { GetServerSidePropsContext } from "next";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { getApiErrors } from "@ui/modules/apollo/helpers";
import { NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { ignoreMaybeArray } from "ui/src/modules/helpers";
import { H1 } from "ui/src/styled";
import { DeleteReservationDocument, ReservationStateChoice } from "@gql/gql-types";
import type { DeleteReservationMutation, DeleteReservationMutationVariables } from "@gql/gql-types";
import { Breadcrumb } from "@/components/Breadcrumb";
import { CancelledLinkSet } from "@/lib/reservation/[id]/cancel";
import { createApolloClient } from "@/modules/apolloClient";
import { getReservationByOrderUuid } from "@/modules/serverUtils";
import { getReservationPath, reservationsPrefix } from "@/modules/urls";

// The webstore sends the user here when the user cancels the order.
function Cancel({ state }: CancelProps): React.ReactElement {
  const { t } = useTranslation();
  const routeList = [
    {
      slug: reservationsPrefix,
      title: t("breadcrumb:reservations"),
    },
    {
      title: t("reservation:cancel.reservation"),
    },
  ] as const;

  return (
    <>
      <Breadcrumb routes={routeList} />
      <H1 $hasNoMargin>
        {state === "cancelled"
          ? t("reservation:reservationCancelledTitle")
          : state === "not-found"
            ? t("reservation:cancelReservationNotFoundTitle")
            : t("reservation:cancelReservationErrorTitle")}
      </H1>
      <CancelledLinkSet />
    </>
  );
}

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, query } = ctx;
  const orderId = ignoreMaybeArray(query.orderId);
  if (!orderId) {
    return NOT_FOUND_SSR_VALUE;
  }

  const apolloClient = createApolloClient(ctx);
  try {
    const reservation = await getReservationByOrderUuid(apolloClient, orderId);

    if (reservation?.pk == null) {
      return NOT_FOUND_SSR_VALUE;
    }

    if (reservation?.state !== ReservationStateChoice.WaitingForPayment) {
      return {
        redirect: {
          destination: getReservationPath(reservation.pk),
          permanent: false,
        },
        props: {
          notFound: true,
        },
      };
    }

    await apolloClient.mutate<DeleteReservationMutation, DeleteReservationMutationVariables>({
      mutation: DeleteReservationDocument,
      variables: {
        input: {
          pk: reservation.pk.toString(),
        },
      },
    });

    return {
      props: {
        state: "cancelled" as const,
        ...(await serverSideTranslations(locale ?? "fi")),
      },
    };
  } catch (err) {
    const errors = getApiErrors(err);
    const notFoundError = errors.find((e) => e.code === "NOT_FOUND");
    return {
      props: {
        state: notFoundError != null ? ("not-found" as const) : ("error" as const),
        ...(await serverSideTranslations(locale ?? "fi")),
      },
    };
  }
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type CancelProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

export default Cancel;
