import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { addYears } from "date-fns";
import { StepState } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { formatApiDate } from "ui/src/modules/date-utils";
import { createNodeId, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { H1 } from "ui/src/styled";
import { ReservationEditPageDocument, MunicipalityChoice } from "@gql/gql-types";
import type { ReservationEditPageQuery, ReservationEditPageQueryVariables } from "@gql/gql-types";
import { Breadcrumb } from "@/components/Breadcrumb";
import { EditStep0, EditStep1 } from "@/lib/reservation/[id]/edit";
import { createApolloClient } from "@/modules/apolloClient";
import { queryOptions } from "@/modules/queryOptions";
import { isReservationEditable, transformReservation } from "@/modules/reservation";
import { PendingReservationFormSchema } from "@/modules/schemas/reservationUnit";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";
import { getReservationPath, reservationsPrefix } from "@/modules/urls";
import { ReservationPageWrapper, ReservationTitleSection } from "@/styled/reservation";
import { StyledStepper } from "@/styled/utils";

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ReservationEditPageWrapperProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

function ReservationEditPage(props: ReservationEditPageWrapperProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const { reservation } = props;

  const options = {
    ...props.options,
    municipality: Object.values(MunicipalityChoice).map((value) => ({
      label: t(`common:municipalities.${value.toUpperCase()}`),
      value: value,
    })),
  };

  const [step, setStep] = useState<0 | 1>(0);

  const form = useForm<PendingReservationFormType>({
    defaultValues: transformReservation(reservation),
    mode: "onChange",
    resolver: zodResolver(PendingReservationFormSchema),
  });

  const { reset } = form;
  useEffect(() => {
    reset(transformReservation(reservation));
  }, [reservation, reset]);

  const title = step === 0 ? "reservation:editReservationTime" : "reservationCalendar:heading.pendingReservation";

  const handleStepClick = (_: React.MouseEvent<HTMLButtonElement>, index: number) => {
    if (index === 0 || index === 1) {
      setStep(index);
    }
  };

  const {
    formState: { isValid, dirtyFields },
  } = form;
  // Only the date and time fields count. The other fields are controls.
  const isDirty = dirtyFields.date || dirtyFields.time || dirtyFields.duration;
  const stepList = [
    {
      label: `1. ${t("reservation:steps.1")}`,
      state: step === 0 ? StepState.available : StepState.completed,
    },
    {
      label: `2. ${t("reservation:steps.2")}`,
      state: step === 1 ? StepState.available : isValid && isDirty ? StepState.available : StepState.disabled,
    },
  ];

  return (
    <ReservationPageWrapper $nRows={5}>
      <ReservationTitleSection>
        <H1 $marginTop="none">{t(title)}</H1>
        <StyledStepper language={i18n.language} selectedStep={step} onStepClick={handleStepClick} steps={stepList} />
      </ReservationTitleSection>
      {step === 0 ? (
        <EditStep0 reservation={reservation} reservationForm={form} nextStep={() => setStep(1)} />
      ) : (
        <EditStep1 reservation={reservation} options={options} onBack={() => setStep(0)} form={form} />
      )}
    </ReservationPageWrapper>
  );
}

function ReservationEditPageWrapper(props: ReservationEditPageWrapperProps): React.ReactElement {
  const { t } = useTranslation();

  const { reservation } = props;
  const routeList = [
    {
      slug: reservationsPrefix,
      title: t("breadcrumb:reservations"),
    },
    {
      slug: getReservationPath(reservation.pk),
      title: t("reservation:reservationName", { id: reservation.pk }),
    },
    {
      title: t("reservation:modifyReservationTime"),
    },
  ] as const;

  return (
    <>
      <Breadcrumb routes={routeList} />
      <ReservationEditPage {...props} />
    </>
  );
}

export default ReservationEditPageWrapper;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, params } = ctx;
  const pk = toNumber(ignoreMaybeArray(params?.id));

  const client = createApolloClient(ctx);

  if (pk == null || pk < 1) {
    return NOT_FOUND_SSR_VALUE;
  }

  const { data } = await client.query<ReservationEditPageQuery, ReservationEditPageQueryVariables>({
    query: ReservationEditPageDocument,
    variables: {
      id: createNodeId("ReservationNode", pk),
      beginDate: formatApiDate(new Date()) ?? "",
      endDate: formatApiDate(addYears(new Date(), 2)) ?? "",
    },
  });
  const { reservation } = data;

  if (reservation == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  if (!isReservationEditable(reservation)) {
    return {
      redirect: {
        permanent: false,
        destination: getReservationPath(reservation.pk),
      },
      props: {
        notFound: true, // for prop narrowing
      },
    };
  }

  if (reservation.reservationUnit.pk == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  const options = await queryOptions(client, locale ?? "");

  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
      reservation,
      options,
    },
  };
}

// IsReservableFields needs the variables $beginDate and $endDate.
export const RESERVATION_EDIT_PAGE_QUERY = gql`
  query ReservationEditPage($id: ID!, $beginDate: Date!, $endDate: Date!) {
    reservation(id: $id) {
      ...EditPageReservation
    }
  }
`;
