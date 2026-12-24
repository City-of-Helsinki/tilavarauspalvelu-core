import React, { useEffect } from "react";
import { useForm } from "react-hook-form";
import type { UseFormReturn } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { ApolloError, gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { uniqBy } from "lodash-es";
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
  ReservationUnitImageType,
  ReservationKind,
  TermsOfUseTypeChoices,
  useCreateImageMutation,
  useCreateReservationUnitMutation,
  useDeleteImageMutation,
  useReservationUnitEditorParametersQuery,
  useReservationUnitEditQuery,
  useReservationUnitCreateUnitQuery,
  useUpdateImageMutation,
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
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { getReservationUnitUrl } from "@/modules/urls";
import {
  convertReservationUnit,
  ReservationUnitEditSchema,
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
import type {
  ImageFormType,
  ReservationUnitEditFormValues,
  SalesItemOption,
  TaxLevelOption,
} from "@lib/reservation-units/[pk]/";

type QueryData = ReservationUnitEditQuery["reservationUnit"];
type TermsOfUseOptionNode = NonNullable<ReservationUnitEditorParametersQuery["termsOfUseAll"]>[number];
type TaxLevelOptionNode = NonNullable<ReservationUnitEditorParametersQuery["taxLevelsAll"]>[number];
type SalesItemOptionNode = NonNullable<ReservationUnitEditorParametersQuery["salesItemsAll"]>[number];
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
function makeTermsOptions(termsList: ReadonlyArray<TermsOfUseOptionNode>, termsType: TermsOfUseTypeChoices) {
  return termsList
    .filter((tou) => termsType === tou?.termsType)
    .map((tou) => {
      return {
        value: tou?.pk ?? "",
        label: tou?.nameFi ?? "no-name",
      };
    });
}

// The pricing mutation rejects a tax level that has no rate in effect today, so it is not an option
function makeTaxLevelOptions(taxLevelList: ReadonlyArray<TaxLevelOptionNode>): TaxLevelOption[] {
  const formatters = getFormatters("fi");
  return taxLevelList.flatMap((n) => {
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

function makeSalesItemOptions(salesItemList: ReadonlyArray<SalesItemOptionNode>): SalesItemOption[] {
  return salesItemList.flatMap((n) => {
    if (n.pk == null || n.taxLevel.pk == null) {
      return [];
    }
    return [{ pk: n.pk, label: n.name, taxLevel: n.taxLevel.pk }];
  });
}

function useImageMutations() {
  const [createImage] = useCreateImageMutation();
  const [delImage] = useDeleteImageMutation();
  const [updateImagetype] = useUpdateImageMutation();

  const reconcileImageChanges = async (resUnitPk: number, images: ImageFormType[]): Promise<boolean> => {
    // delete deleted images
    try {
      const deletePromises = images
        .filter((image) => image.deleted)
        .map((image) => delImage({ variables: { pk: image.pk?.toString() ?? "" } }));
      await Promise.all(deletePromises);
    } catch {
      return false;
    }

    // create images
    try {
      const addPromises = images
        .filter((image) => image.pk == null || image.pk < 0)
        .map((image) =>
          createImage({
            variables: {
              image: image.bytes,
              reservationUnit: resUnitPk,
              imageType: image.imageType ?? ReservationUnitImageType.Other,
            },
          })
        );

      await Promise.all(addPromises);
    } catch {
      return false;
    }

    // change imagetypes
    try {
      const changeTypePromises = images
        .filter((image) => !image.deleted)
        .filter((image) => image.pk && image.pk > 0)
        .filter((image) => image.imageType !== image.originalImageType)
        .map((image) => {
          return updateImagetype({
            variables: {
              pk: image.pk ?? 0,
              imageType: image.imageType ?? ReservationUnitImageType.Other,
            },
          });
        });

      await Promise.all(changeTypePromises);
    } catch {
      return false;
    }

    return true;
  };

  return [reconcileImageChanges];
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
}: {
  reservationUnit?: Node;
  form: UseFormReturn<ReservationUnitEditFormValues>;
  refetch: () => void;
  previewUrlPrefix: string;
  unitPk: number;
}): React.ReactElement | null {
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

  // The values that the reservation unit has now stay options, even when they are archived.
  const componentList = (reservationUnit?.reservationUnitPricingGroups ?? []).flatMap(
    (group) => group.pricingGroup.components
  );
  const taxLevelList = uniqBy(
    filterNonNullable([...(parametersData?.taxLevelsAll ?? []), ...componentList.map((c) => c.taxLevel)]),
    (n) => n.pk
  );
  const salesItemList = uniqBy(
    filterNonNullable([...(parametersData?.salesItemsAll ?? []), ...componentList.map((c) => c.salesItem)]),
    (n) => n.pk
  );
  const termsList = uniqBy(
    filterNonNullable([
      ...(parametersData?.termsOfUseAll ?? []),
      reservationUnit?.pricingTerms,
      reservationUnit?.serviceSpecificTerms,
      reservationUnit?.paymentTerms,
      reservationUnit?.cancellationTerms,
    ]),
    (n) => n.pk
  );
  const cancellationRuleList = uniqBy(
    filterNonNullable([
      ...(parametersData?.reservationUnitCancellationRulesAll ?? []),
      reservationUnit?.cancellationRule,
    ]),
    (n) => n.pk
  );
  const equipmentList = uniqBy(
    filterNonNullable([...(parametersData?.equipmentsAll ?? []), ...(reservationUnit?.equipments ?? [])]),
    (n) => n.pk
  );
  const intendedUseList = uniqBy(
    filterNonNullable([...(parametersData?.intendedUsesAll ?? []), ...(reservationUnit?.intendedUses ?? [])]),
    (n) => n.pk
  );
  const reservationUnitTypeList = uniqBy(
    filterNonNullable([...(parametersData?.reservationUnitTypesAll ?? []), reservationUnit?.reservationUnitType]),
    (n) => n.pk
  );

  const taxLevelOptions = makeTaxLevelOptions(taxLevelList);
  const salesItemOptions = makeSalesItemOptions(salesItemList);
  const pricingTermsOptions = makeTermsOptions(termsList, TermsOfUseTypeChoices.Pricing);

  const serviceSpecificTermsOptions = makeTermsOptions(termsList, TermsOfUseTypeChoices.Service);
  const paymentTermsOptions = makeTermsOptions(termsList, TermsOfUseTypeChoices.Payment);
  const cancellationTermsOptions = makeTermsOptions(termsList, TermsOfUseTypeChoices.Cancellation);

  const cancellationRuleOptions = cancellationRuleList.map((n) => ({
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
      const success = await reconcileImageChanges?.(upPk, images);
      if (success) {
        const tkey =
          formValues.pk === 0
            ? "reservationUnitEditor:reservationUnitCreatedNotification"
            : "reservationUnitEditor:reservationUnitUpdatedNotification";
        if (!isHaukiExportFailed) {
          successToast({ text: t(tkey, { name: getValues("nameFi") }) });
        }
        // redirect if new one was created
        if (formValues.pk === 0 && upPk > 0) {
          await router.push(getReservationUnitUrl(unitPk, upPk));
        } else {
          refetch();
        }
      } else {
        const msg = t("reservationUnitEditor:imageSaveFailed");
        throw new Error(msg);
      }
    } else if (upPk == null) {
      const msg = t("reservationUnitEditor:saveFailed", { error: "" });
      throw new Error(msg);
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
          equipments={equipmentList}
          intendedUses={intendedUseList}
          reservationUnitTypes={reservationUnitTypeList}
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

type PageProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PropsNarrowed = Exclude<PageProps, { notFound: boolean }>;

/// Wrap the editor so we never reset the form after async loading (because of HDS TimeInput bug)
export default function EditorPage(props: PropsNarrowed): React.ReactElement {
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
      haukiUrl
      cancellationRule {
        id
        pk
        nameFi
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
        nameFi
        termsType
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
        nameFi
        termsType
      }
      cancellationTerms {
        id
        pk
        nameFi
        termsType
      }
      serviceSpecificTerms {
        id
        pk
        nameFi
        termsType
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
        id
        pk
        accessType
        beginDate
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

export const CREATE_IMAGE = gql`
  mutation CreateImage($image: Upload!, $reservationUnit: Int!, $imageType: ReservationUnitImageType!) {
    createReservationUnitImage(input: { image: $image, reservationUnit: $reservationUnit, imageType: $imageType }) {
      pk
    }
  }
`;

export const DELETE_IMAGE = gql`
  mutation DeleteImage($pk: ID!) {
    deleteReservationUnitImage(input: { pk: $pk }) {
      deleted
    }
  }
`;

export const UPDATE_IMAGE_TYPE = gql`
  mutation UpdateImage($pk: Int!, $imageType: ReservationUnitImageType!) {
    updateReservationUnitImage(input: { pk: $pk, imageType: $imageType }) {
      pk
    }
  }
`;

export const RESERVATION_UNIT_EDITOR_PARAMETERS = gql`
  query ReservationUnitEditorParameters($equipmentsOrderBy: EquipmentOrderingChoices) {
    equipmentsAll(orderBy: [$equipmentsOrderBy]) {
      id
      nameFi
      pk
    }
    taxLevelsAll {
      id
      pk
      nameFi
      currentPercentage
    }
    salesItemsAll(orderBy: [nameAsc]) {
      id
      pk
      name
      taxLevel {
        id
        pk
      }
    }
    intendedUsesAll {
      id
      pk
      nameFi
    }
    reservationUnitTypesAll {
      id
      nameFi
      pk
    }
    termsOfUseAll {
      id
      pk
      nameFi
      termsType
    }
    reservationUnitCancellationRulesAll {
      id
      nameFi
      pk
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
