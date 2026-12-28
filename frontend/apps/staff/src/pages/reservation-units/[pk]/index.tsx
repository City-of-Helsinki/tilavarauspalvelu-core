import React, { useEffect } from "react";
import { useForm } from "react-hook-form";
import type { UseFormReturn } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { ApolloError, gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useSearchParams } from "next/navigation";
import { useRouter } from "next/router";
import styled from "styled-components";
import { errorToast, successToast, warningToast } from "ui/src/components/toast";
import { useToastIfQueryParam } from "ui/src/hooks";
import { breakpoints } from "ui/src/modules/const";
import { createNodeId, filterNonNullable, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { formatters as getFormatters } from "ui/src/modules/number-formatters";
import { Flex } from "ui/src/styled";
import {
  EquipmentOrderingChoices,
  ReservationKind,
  TermsOfUseTypeChoices,
  useCreateReservationUnitMutation,
  useReservationUnitEditorParametersQuery,
  useReservationUnitEditQuery,
  useReservationUnitCreateUnitQuery,
  useUpdateReservationUnitMutation,
  UserPermissionChoice,
} from "@gql/gql-types";
import type {
  CreateReservationUnitMutation,
  ReservationUnitEditorParametersQuery,
  ReservationUnitEditQuery,
  UpdateReservationUnitMutation,
} from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { Error404 } from "@/components/Error404";
import { useEnvContext } from "@/context/EnvContext";
import { useModal } from "@/context/ModalContext";
import { useImageMutations } from "@/lib/reservation-units/[pk]/useImageMutations";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { getReservationUnitUrl } from "@/modules/urls";
import { ReservationUnitEditSchema } from "@/schemas";
import type { ReservationUnitEditFormValues } from "@/schemas";
import {
  convertReservationUnit,
  transformReservationUnit,
  SeasonalSection,
  DisplayUnit,
  BottomButtonsStripe,
  BasicSection,
  TermsSection,
  DescriptionSection,
  OpeningHoursSection,
  CommunicationSection,
  AccessTypeSection,
  ReservationUnitSettingsSection,
  PricingSection,
  ErrorInfo,
} from "@lib/reservation-units/[pk]/";
import type { SalesItemOption, TaxLevelOption } from "@lib/reservation-units/[pk]/";

type QueryData = ReservationUnitEditQuery["reservationUnit"];
type Node = NonNullable<QueryData>;

// Override the Accordion style: force border even if the accordion is open
// because the last section is not an accordion but a button and it looks funny otherwise
const StyledContainerMedium = styled(Flex)`
  & > div:nth-last-of-type(2) > div {
    /* stylelint-disable-next-line csstools/value-no-unknown-custom-properties */
    border-bottom: 1px solid var(--border-color);
  }

  /* NOTE some magic values so the sticky buttons don't hide the bottom of the page */
  padding-bottom: 6rem;
  @media (min-width: ${breakpoints.m}) {
    padding-bottom: 5rem;
  }
`;

// Terms PK is not a number but any valid string
function makeTermsOptions(
  parameters: ReservationUnitEditorParametersQuery | undefined,
  termsType: TermsOfUseTypeChoices
) {
  return filterNonNullable(parameters?.termsOfUse?.edges.map((e) => e?.node))
    .filter((tou) => termsType === tou?.termsType)
    .map((tou) => {
      return {
        value: tou?.pk ?? "",
        label: tou?.nameFi ?? "no-name",
      };
    });
}

// The pricing mutation rejects a tax level that has no rate in effect today, so it is not an option
function makeTaxLevelOptions(parameters: ReservationUnitEditorParametersQuery | undefined): TaxLevelOption[] {
  const formatters = getFormatters("fi");
  return filterNonNullable(parameters?.taxLevels?.edges.map((e) => e?.node)).flatMap((n) => {
    const percentage = toNumber(n.currentPercentage);
    if (n.pk == null || percentage == null) {
      return [];
    }
    return [
      {
        pk: n.pk,
        percentage,
        label: `${n.nameFi ?? "no-name"} (${formatters.strippedDecimal?.format(percentage)} %)`,
      },
    ];
  });
}

function makeSalesItemOptions(parameters: ReservationUnitEditorParametersQuery | undefined): SalesItemOption[] {
  return filterNonNullable(parameters?.salesItems?.edges.map((e) => e?.node)).flatMap((n) => {
    if (n.pk == null || n.taxLevel.pk == null) {
      return [];
    }
    return [{ pk: n.pk, label: n.name, taxLevel: n.taxLevel.pk }];
  });
}

// Button stripe floats on top of the form so add padding
const ReservationUnitForm = styled.form`
  padding-bottom: var(--spacing-3-xl);
`;

const getPk = (d: UpdateReservationUnitMutation | CreateReservationUnitMutation | null | undefined) => {
  if (d == null) {
    return null;
  }
  if ("updateReservationUnit" in d) {
    return d.updateReservationUnit?.pk ?? null;
  }
  if ("createReservationUnit" in d) {
    return d.createReservationUnit?.pk ?? null;
  }
  return null;
};

const getIsHaukiExportFailed = (
  d: UpdateReservationUnitMutation | CreateReservationUnitMutation | null | undefined
) => {
  if (d == null) {
    return false;
  }
  if ("updateReservationUnit" in d) {
    return d.updateReservationUnit?.haukiExportFailed === true;
  }
  if ("createReservationUnit" in d) {
    return d.createReservationUnit?.haukiExportFailed === true;
  }
  return false;
};

function ReservationUnitEditor({
  reservationUnit,
  form,
  refetch,
  previewUrlPrefix,
  unitPk,
}: Readonly<{
  reservationUnit?: Node;
  form: UseFormReturn<ReservationUnitEditFormValues>;
  refetch: () => void;
  previewUrlPrefix: string;
  unitPk: number;
}>): React.ReactElement | null {
  // ----------------------------- State and Hooks ----------------------------
  const { t } = useTranslation();
  const router = useRouter();
  const { setModalContent } = useModal();
  const [reconcileImageChanges] = useImageMutations();
  const params = useSearchParams();

  const [updateMutation] = useUpdateReservationUnitMutation();
  const [createMutation] = useCreateReservationUnitMutation();

  const { data: parametersData } = useReservationUnitEditorParametersQuery({
    onError: (_) => {
      errorToast({ text: t("errors:errorFetchingData") });
    },
    variables: {
      equipmentsOrderBy: EquipmentOrderingChoices.CategoryRankAsc,
    },
  });

  // Fetch unit data only when creating a new reservation unit
  const { data: unitData } = useReservationUnitCreateUnitQuery({
    variables: { id: createNodeId("UnitNode", unitPk) },
    fetchPolicy: "network-only",
    skip: unitPk <= 0,
  });
  const unit = reservationUnit?.unit ?? unitData?.unit;

  useToastIfQueryParam({
    key: ["error_code", "error_message"],
    message: t("reservationUnit:editErrorMessage", {
      code: params.get("error_code"),
      message: params.get("error_message"),
    }),
    type: "error",
  });

  // ----------------------------- Constants ---------------------------------

  const taxLevelOptions = makeTaxLevelOptions(parametersData);
  const salesItemOptions = makeSalesItemOptions(parametersData);
  const pricingTermsOptions = makeTermsOptions(parametersData, TermsOfUseTypeChoices.Pricing);

  const serviceSpecificTermsOptions = makeTermsOptions(parametersData, TermsOfUseTypeChoices.Service);
  const paymentTermsOptions = makeTermsOptions(parametersData, TermsOfUseTypeChoices.Payment);
  const cancellationTermsOptions = makeTermsOptions(parametersData, TermsOfUseTypeChoices.Cancellation);

  const cancellationRuleOptions = filterNonNullable(
    parametersData?.reservationUnitCancellationRules?.edges.map((e) => e?.node)
  ).map((n) => ({
    value: n?.pk ?? -1,
    label: n?.nameFi ?? "no-name",
  }));

  // ----------------------------- Callbacks ----------------------------------
  const { getValues, watch, handleSubmit } = form;

  const kind = watch("reservationKind");
  const isDirect = kind === ReservationKind.Direct || kind === ReservationKind.DirectAndSeason;
  const isSeasonal = kind === ReservationKind.Season || kind === ReservationKind.DirectAndSeason;

  // unsafe because the handleSubmit doesn't pass return value (so throw is the only way to manipulate control flow)
  const onSubmit = async (formValues: ReservationUnitEditFormValues) => {
    const { pk, ...input } = transformReservationUnit(formValues, taxLevelOptions);
    const promise =
      pk != null
        ? updateMutation({ variables: { input: { ...input, pk } } })
        : createMutation({
            variables: { input: { ...input, unit: unitPk } },
          });

    const { data, errors: mutationErrors } = await promise;
    if (mutationErrors != null && mutationErrors.length > 0) {
      throw new ApolloError({
        graphQLErrors: mutationErrors,
      });
    }

    const upPk = getPk(data);
    const isHaukiExportFailed = getIsHaukiExportFailed(data);

    // crude way to handle different logic for archive vs save (avoids double toast)
    if (upPk) {
      if (isHaukiExportFailed) {
        warningToast({ text: t("reservationUnitEditor:haukiExportFailedNotification") });
      }
      const { images } = formValues;
      // res unit is saved, we can save changes to images
      const isImagesSaved = await reconcileImageChanges(upPk, images);
      if (isImagesSaved && !isHaukiExportFailed) {
        const tkey =
          formValues.pk === 0
            ? "reservationUnitEditor:reservationUnitCreatedNotification"
            : "reservationUnitEditor:reservationUnitUpdatedNotification";
        successToast({ text: t(tkey, { name: getValues("nameFi") }) });
      }
      // The reservation unit is saved even when its images are not, so a new one still moves to its own page.
      if (formValues.pk === 0 && upPk > 0) {
        await router.push(getReservationUnitUrl(unitPk, upPk));
      } else {
        refetch();
      }
    } else if (upPk == null) {
      // displayError shows the general error for this, because it is not an API error.
      throw new Error("The saved reservation unit has no pk");
    }
    return upPk;
  };

  return (
    <ReservationUnitForm onSubmit={handleSubmit(onSubmit)} noValidate>
      <StyledContainerMedium>
        <DisplayUnit
          heading={reservationUnit?.nameFi ?? t("reservationUnitEditor:defaultHeading")}
          unit={unit}
          reservationState={reservationUnit?.reservationState}
          unitState={reservationUnit?.publishingState}
        />
        <ErrorInfo form={form} />
        <BasicSection form={form} spaces={unit?.spaces ?? []} />
        <DescriptionSection
          form={form}
          equipmentList={parametersData?.equipmentsAll}
          intendedUseList={filterNonNullable(parametersData?.intendedUses?.edges.map((edge) => edge?.node))}
          reservationUnitTypeList={filterNonNullable(
            parametersData?.reservationUnitTypes?.edges.map((edge) => edge?.node)
          )}
        />
        <ReservationUnitSettingsSection form={form} cancellationRuleOptions={cancellationRuleOptions} />
        <PricingSection
          form={form}
          taxLevelOptions={taxLevelOptions}
          salesItemOptions={salesItemOptions}
          pricingTermsOptions={pricingTermsOptions}
        />
        {isDirect && (
          <TermsSection
            form={form}
            options={{
              service: serviceSpecificTermsOptions,
              payment: paymentTermsOptions,
              cancellation: cancellationTermsOptions,
            }}
          />
        )}
        <CommunicationSection form={form} />
        <OpeningHoursSection reservationUnit={reservationUnit} previewUrlPrefix={previewUrlPrefix} />

        {isSeasonal && <SeasonalSection form={form} />}
        <AccessTypeSection form={form} accessTypes={reservationUnit?.accessTypes || []} />
      </StyledContainerMedium>

      <BottomButtonsStripe
        reservationUnit={reservationUnit}
        unit={unit}
        previewUrlPrefix={previewUrlPrefix}
        setModalContent={setModalContent}
        onSubmit={onSubmit}
        form={form}
      />
    </ReservationUnitForm>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type EditorPageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

/// Wrap the editor so we never reset the form after async loading (because of HDS TimeInput bug)
export default function EditorPage(props: EditorPageProps): React.ReactElement {
  const { reservationUnitPk, unitPk } = props;
  const {
    data,
    loading: isLoading,
    refetch,
  } = useReservationUnitEditQuery({
    variables: { id: createNodeId("ReservationUnitNode", reservationUnitPk) },
    skip: reservationUnitPk <= 0,
  });

  const { env } = useEnvContext();

  const reservationUnit = data?.reservationUnit ?? undefined;

  const form = useForm<ReservationUnitEditFormValues>({
    mode: "onBlur",
    // NOTE disabling because it throws an error when submitting because it can't focus the field
    // this happens for field errors in the zod schema where the field is created using an array
    // for example notesWhenApplyingEn, notesWhenApplyingFi, notesWhenApplyingSv
    shouldFocusError: false,
    defaultValues: {
      ...convertReservationUnit(reservationUnit),
    },
    resolver: zodResolver(ReservationUnitEditSchema),
  });
  const { reset } = form;
  useEffect(() => {
    if (data?.reservationUnit != null) {
      reset({
        ...convertReservationUnit(data.reservationUnit),
      });
    }
  }, [data, reset]);

  const isNew = unitPk !== 0 && reservationUnitPk === 0;
  if (!isNew && reservationUnitPk === 0) {
    return <Error404 />;
  }
  // the pk is valid but not found in the backend
  if (!isNew && !isLoading && reservationUnit == null) {
    return <Error404 />;
  }

  const cleanPreviewUrlPrefix = env.reservationUnitPreviewUrl.replace(/\/$/, "");

  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanManageReservationUnits}>
      <ReservationUnitEditor
        reservationUnit={reservationUnit}
        form={form}
        refetch={refetch}
        previewUrlPrefix={cleanPreviewUrlPrefix}
        unitPk={unitPk}
      />
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ query, locale }: GetServerSidePropsContext) {
  const reservationUnitPk = toNumber(ignoreMaybeArray(query.pk)) ?? 0;
  const unitPk = toNumber(ignoreMaybeArray(query.id)) ?? 0;

  if (reservationUnitPk <= 0 && unitPk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      unitPk,
      reservationUnitPk,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export const RESERVATION_UNIT_EDIT_UNIT_FRAGMENT = gql`
  fragment ReservationUnitEditUnit on UnitNode {
    ...UnitSubpageHead
    spaces {
      id
      pk
      nameFi
      maxPersons
      surfaceArea
      resources {
        id
        pk
        nameFi
        locationType
      }
    }
  }
`;

export const RESERVATION_UNIT_EDIT_QUERY = gql`
  query ReservationUnitEdit($id: ID!) {
    reservationUnit(id: $id) {
      id
      pk
      publishingState
      reservationState
      reservationForm
      images {
        pk
        ...Image
      }
      ...OpeningHoursSectionFields
      ...BottomButtonsStripeFields
      cancellationRule {
        id
        pk
      }
      requireReservationHandling
      nameFi
      nameSv
      nameEn
      isDraft
      authentication
      spaces {
        id
        pk
        nameFi
      }
      resources {
        id
        pk
        nameFi
      }
      intendedUses {
        id
        pk
        nameFi
      }
      pricingTerms {
        id
        pk
      }
      reservationUnitType {
        id
        pk
        nameFi
      }
      extUuid
      requireAdultReservee
      notesWhenApplyingFi
      notesWhenApplyingSv
      notesWhenApplyingEn
      reservationKind
      reservationPendingInstructionsFi
      reservationPendingInstructionsSv
      reservationPendingInstructionsEn
      reservationConfirmedInstructionsFi
      reservationConfirmedInstructionsSv
      reservationConfirmedInstructionsEn
      reservationCancelledInstructionsFi
      reservationCancelledInstructionsSv
      reservationCancelledInstructionsEn
      maxReservationDuration
      minReservationDuration
      reservationStartInterval
      paymentType
      reservationsMinDaysBefore
      reservationsMaxDaysBefore
      equipments {
        id
        pk
        nameFi
      }
      unit {
        ...ReservationUnitEditUnit
      }
      minPersons
      maxPersons
      surfaceArea
      descriptionFi
      descriptionSv
      descriptionEn
      paymentTerms {
        id
        pk
      }
      cancellationTerms {
        id
        pk
      }
      serviceSpecificTerms {
        id
        pk
      }
      reservationBlockWholeDay
      bufferTimeBefore
      bufferTimeAfter
      contactInformation
      reservationBeginsAt
      reservationEndsAt
      publishBeginsAt
      publishEndsAt
      maxReservationsPerUser
      ...OwnPricingFields
      applicationRoundTimeSlots {
        ...ApplicationRoundTimeSlots
      }
      accessTypes(isActiveOrFuture: true) {
        ...AccessTypeSectionFields
      }
    }
  }
`;

export const UPDATE_RESERVATION_UNIT = gql`
  mutation UpdateReservationUnit($input: ReservationUnitUpdateMutationInput!) {
    updateReservationUnit(input: $input) {
      pk
      haukiExportFailed
    }
  }
`;

export const CREATE_RESERVATION_UNIT = gql`
  mutation CreateReservationUnit($input: ReservationUnitCreateMutationInput!) {
    createReservationUnit(input: $input) {
      pk
      haukiExportFailed
    }
  }
`;

export const RESERVATION_UNIT_EDITOR_PARAMETERS = gql`
  query ReservationUnitEditorParameters($equipmentsOrderBy: EquipmentOrderingChoices) {
    equipmentsAll(orderBy: [$equipmentsOrderBy]) {
      ...DescriptionSectionEquipmentFields
    }
    taxLevels {
      edges {
        node {
          id
          pk
          nameFi
          currentPercentage
        }
      }
    }
    salesItems(orderBy: [nameAsc]) {
      edges {
        node {
          id
          pk
          name
          taxLevel {
            id
            pk
          }
        }
      }
    }
    intendedUses {
      edges {
        node {
          ...DescriptionSectionIntendedUseFields
        }
      }
    }
    reservationUnitTypes {
      edges {
        node {
          ...DescriptionSectionReservationUnitTypeFields
        }
      }
    }
    termsOfUse {
      edges {
        node {
          id
          pk
          nameFi
          termsType
        }
      }
    }
    reservationUnitCancellationRules {
      edges {
        node {
          id
          nameFi
          pk
        }
      }
    }
  }
`;

export const RESERVATION_UNIT_CREATE_UNIT_QUERY = gql`
  query ReservationUnitCreateUnit($id: ID!) {
    unit(id: $id) {
      id
      pk
      nameFi
      ...ReservationUnitEditUnit
    }
  }
`;
