import React, { useEffect } from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useRouter } from "next/router";
import { NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { ignoreMaybeArray } from "ui/src/modules/helpers";
import { CenterSpinner } from "ui/src/styled";
import { OrderStatus, useReservationStateQuery } from "@gql/gql-types";
import { createApolloClient } from "@/modules/apolloClient";
import { WEBSTORE_SUCCESS_POLL_INTERVAL_MS, WEBSTORE_SUCCESS_POLL_TIMEOUT_MS } from "@/modules/const";
import { getWebstoreSuccessRedirectUrl } from "@/modules/reservation";
import { getReservationByOrderUuid } from "@/modules/serverUtils";
import { getReservationPath } from "@/modules/urls";

// The webstore sends the user here after a successful payment.
// The webstore does not know the reservation pk, so the page finds the reservation by the order id.
export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, query } = ctx;

  const orderId = ignoreMaybeArray(query.orderId);
  if (!orderId) {
    return NOT_FOUND_SSR_VALUE;
  }

  const apolloClient = createApolloClient(ctx);
  // The reservation exists already if the order id is valid.
  const reservation = await getReservationByOrderUuid(apolloClient, orderId);
  if (reservation == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  const destination = getWebstoreSuccessRedirectUrl(reservation);
  if (destination != null) {
    return {
      redirect: {
        permanent: false,
        destination,
      },
      // type narrowing requires this
      props: {
        notFound: true,
      },
    };
  }

  return {
    props: {
      reservation,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

/// Shows a loading page until the backend gets the payment webhook.
/// The reservation is paid, but the backend has not updated its state yet.
export default function Page({ reservation }: PageProps): React.ReactElement {
  const { data, stopPolling } = useReservationStateQuery({
    variables: {
      id: reservation.id,
    },
    pollInterval: WEBSTORE_SUCCESS_POLL_INTERVAL_MS,
  });

  const router = useRouter();
  useEffect(() => {
    const endPolling = setTimeout(async () => {
      stopPolling();
      await router.replace(getReservationPath(reservation.pk, undefined, "polling_timeout"));
    }, WEBSTORE_SUCCESS_POLL_TIMEOUT_MS);
    return () => clearTimeout(endPolling);
  }, [stopPolling, reservation.pk, router]);

  useEffect(() => {
    const reservation = data?.reservation;
    if (
      reservation == null ||
      (reservation.paymentOrder?.status !== OrderStatus.Paid &&
        reservation.paymentOrder?.status !== OrderStatus.PaidByInvoice)
    ) {
      return;
    }
    const redirectUrl = getWebstoreSuccessRedirectUrl(reservation);
    if (redirectUrl != null) {
      stopPolling();
      void router.replace(redirectUrl);
    }
  }, [data, router, stopPolling]);

  return <CenterSpinner />;
}

export const GET_RESERVATION_STATE = gql`
  query ReservationState($id: ID!) {
    reservation(id: $id) {
      id
      pk
      state
      paymentOrder {
        id
        status
        handledPaymentDueBy
      }
    }
  }
`;
