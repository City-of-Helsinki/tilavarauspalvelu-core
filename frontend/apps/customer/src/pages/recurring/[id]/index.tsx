import React, { useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { Notification, NotificationSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useSearchParams } from "next/navigation";
import {
  createNodeId,
  filterNonNullable,
  getLocalizationLang,
  ignoreMaybeArray,
  toNumber,
  getTranslation,
} from "ui/src/modules/helpers";
import type { ReadonlyDeep } from "ui/src/modules/helpers";
import { H1 } from "ui/src/styled";
import {
  ApplicationRoundDocument,
  ApplicationRoundStatusChoice,
  CreateApplicationDocument,
  CurrentUserDocument,
  ReservationKind,
} from "@gql/gql-types";
import type {
  ApplicationCreateMutationInput,
  ApplicationRoundQuery,
  ApplicationRoundQueryVariables,
  CreateApplicationMutation,
  CreateApplicationMutationVariables,
  CurrentUserQuery,
} from "@gql/gql-types";
import { Breadcrumb } from "@/components/Breadcrumb";
import { ListWithPagination } from "@/components/ListWithPagination";
import { SeasonalSearchForm } from "@/components/SeasonalSearchForm";
import type { SearchFormValues } from "@/components/SeasonalSearchForm";
import { SortingComponent } from "@/components/SortingComponent";
import { useReservationUnitList } from "@/hooks";
import { useSearchQuery } from "@/hooks/useSearchQuery";
import { useSearchModify } from "@/hooks/useSearchValues";
import { StartApplicationBar, RecurringCard } from "@/lib/recurring/[id]";
import { createApolloClient } from "@/modules/apolloClient";
import { getSearchOptions, processVariables } from "@/modules/search";
import { getApplicationPath, getLocalizedRedirectPath, seasonalPrefix } from "@/modules/urls";

function subscribeToNothing(): () => void {
  return () => {};
}

function getPortalTarget(): HTMLElement | null {
  return document.body;
}

function getServerPortalTarget(): HTMLElement | null {
  return null;
}

type SeasonalSearchProps = ReadonlyDeep<Pick<NarrowedProps, "applicationRound" | "options">>;

function SeasonalSearch({ applicationRound, options }: Readonly<SeasonalSearchProps>): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const searchValues = useSearchParams();

  const { handleSearch } = useSearchModify();
  // The server has no document. React renders the start application bar after hydration.
  const portalTarget = useSyncExternalStore(subscribeToNothing, getPortalTarget, getServerPortalTarget);

  const onSearch: (criteria: SearchFormValues) => Promise<void> = async (criteria) => {
    await handleSearch(criteria, true);
  };

  const {
    selectReservationUnit,
    removeReservationUnit,
    containsReservationUnit,
    // Hide other application rounds' reservation units
  } = useReservationUnitList(applicationRound);

  const variables = processVariables({
    values: searchValues,
    language: i18n.language,
    kind: ReservationKind.Season,
    applicationRound: applicationRound.pk ?? 0,
    reservationPeriodBeginDate: applicationRound?.reservationPeriodBeginDate,
    reservationPeriodEndDate: applicationRound?.reservationPeriodEndDate,
  });
  const query = useSearchQuery(variables);
  const { data, isLoading, error, fetchMore, previousData } = query;

  const currData = data ?? previousData;
  const reservationUnits = filterNonNullable(currData?.reservationUnits?.edges?.map((e) => e?.node));
  const pageInfo = currData?.reservationUnits?.pageInfo;

  const routes = [
    {
      slug: seasonalPrefix,
      title: t("breadcrumb:recurring"),
    },
    {
      title: getTranslation(applicationRound, "name", lang),
    },
  ] as const;

  return (
    <>
      <Breadcrumb routes={routes} />
      <div>
        <H1 $marginTop="none">{t("applicationRound:search.title")}</H1>
        <p>{t("applicationRound:search.subtitle")}</p>
      </div>
      {error ? (
        <Notification size={NotificationSize.Small} type="alert">
          {t("errors:search")}
        </Notification>
      ) : null}
      <SeasonalSearchForm options={options} isLoading={isLoading} handleSearch={onSearch} />
      <ListWithPagination
        items={reservationUnits?.map((ru) => (
          <RecurringCard
            selectReservationUnit={selectReservationUnit}
            containsReservationUnit={containsReservationUnit}
            removeReservationUnit={removeReservationUnit}
            reservationUnit={ru}
            key={ru.pk}
          />
        ))}
        isLoading={isLoading}
        hasMoreData={query.hasMoreData}
        pageInfo={pageInfo}
        fetchMore={(cursor) => fetchMore(cursor)}
        sortingComponent={<SortingComponent />}
      />
      {portalTarget != null
        ? createPortal(<StartApplicationBar applicationRound={applicationRound} />, portalTarget)
        : null}
    </>
  );
}

type Props = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type NarrowedProps = Exclude<Props, { notFound: boolean }>;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, params, query } = ctx;
  const apolloClient = createApolloClient(ctx);
  const pk = toNumber(ignoreMaybeArray(params?.id));
  const isPostLogin = query.isPostLogin === "true";

  const notFound = {
    notFound: true,
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
      notFound: true,
    },
  };
  if (pk == null || pk <= 0) {
    return notFound;
  }
  const { data } = await apolloClient.query<ApplicationRoundQuery, ApplicationRoundQueryVariables>({
    query: ApplicationRoundDocument,
    variables: {
      id: createNodeId("ApplicationRoundNode", pk),
    },
  });
  const { applicationRound } = data;
  if (applicationRound == null) {
    return notFound;
  }
  if (applicationRound.status !== ApplicationRoundStatusChoice.Open) {
    return {
      redirect: {
        permanent: false,
        destination: getLocalizedRedirectPath(seasonalPrefix, ctx),
      },
      props: {
        notFound: true, // for prop narrowing
      },
    };
  }

  const { data: userData } = await apolloClient.query<CurrentUserQuery>({
    query: CurrentUserDocument,
  });

  if (isPostLogin && userData.currentUser != null) {
    const input: ApplicationCreateMutationInput = {
      applicationRound: applicationRound.pk ?? 0,
    };

    // don't catch errors here -> results in 500 page
    // we can't display proper error message to user (no page for it)
    // and we can't handle them
    const mutRes = await apolloClient.mutate<CreateApplicationMutation, CreateApplicationMutationVariables>({
      mutation: CreateApplicationDocument,
      variables: {
        input,
      },
    });

    if (mutRes.data?.createApplication?.pk) {
      const { pk } = mutRes.data.createApplication;
      const selected = query.selectedReservationUnits ?? [];
      const forwardParams = new URLSearchParams();
      for (const s of selected) {
        forwardParams.append("selectedReservationUnits", s);
      }
      const url = `${getApplicationPath(pk, "page1")}?${forwardParams.toString()}`;
      return {
        redirect: {
          permanent: false,
          destination: getLocalizedRedirectPath(url, ctx),
        },
        props: {
          notFound: true, // for prop narrowing
        },
      };
    }
  }

  const opts = await getSearchOptions(apolloClient, "seasonal", locale ?? "fi");
  return {
    props: {
      applicationRound,
      options: opts,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export default SeasonalSearch;

export const APPLICATION_ROUND_QUERY = gql`
  query ApplicationRound($id: ID!) {
    applicationRound(id: $id) {
      id
      pk
      nameFi
      nameEn
      nameSv
      status
      reservationPeriodBeginDate
      reservationPeriodEndDate
      reservationUnits {
        id
        pk
      }
    }
  }
`;

export const CREATE_APPLICATION_MUTATION = gql`
  mutation CreateApplication($input: ApplicationCreateMutationInput!) {
    createApplication(input: $input) {
      pk
    }
  }
`;
