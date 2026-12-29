import React, { useState } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { formatDate, parseApiDate } from "ui/src/modules/date-utils";
import { createNodeId } from "ui/src/modules/helpers";
import { Flex } from "ui/src/styled";
import { useReservationDateOfBirthQuery, useApplicationDateOfBirthQuery } from "@gql/gql-types";
import type { ReservationDateOfBirthQuery, ApplicationDateOfBirthQuery } from "@gql/gql-types";

// The backend logs every dateOfBirth request.
// Keep it in a separate query, and run it only when the user asks for it.
export const APPLICATION_DATE_OF_BIRTH_QUERY = gql`
  query ApplicationDateOfBirth($id: ID!) {
    application(id: $id) {
      id
      user {
        id
        pk
        dateOfBirth
      }
    }
  }
`;

const Button = styled.button`
  margin: 0;
  padding: 0;
  border: none;
  background: none;
  color: var(--color-bus);
  text-decoration: underline;
`;

function getUser(data: ReservationDateOfBirthQuery | ApplicationDateOfBirthQuery | undefined) {
  if (data == null) {
    return null;
  }
  if ("reservation" in data) {
    return data.reservation?.user;
  }
  if ("application" in data) {
    return data.application?.user;
  }
  return null;
}

type BirthDateProps = Readonly<
  | {
      reservationPk: number;
    }
  | {
      applicationPk: number;
    }
>;

/// Shows or hides the birth date of the user.
/// It queries through the reservation or the application, because most users have no permission to query users.
export function BirthDate(props: BirthDateProps): React.ReactElement {
  const [isVisible, setIsVisible] = useState(false);

  const reservationPk = "reservationPk" in props ? props.reservationPk : null;
  const applicationPk = "applicationPk" in props ? props.applicationPk : null;

  const {
    data: dataReservation,
    loading: isReservationLoading,
    error: errorReservation,
  } = useReservationDateOfBirthQuery({
    variables: {
      id: createNodeId("ReservationNode", reservationPk ?? 0),
    },
    fetchPolicy: "no-cache",
    skip: !reservationPk || !isVisible,
  });

  const {
    data: dataApplication,
    loading: isApplicationLoading,
    error: errorApplication,
  } = useApplicationDateOfBirthQuery({
    variables: {
      id: createNodeId("ApplicationNode", applicationPk ?? 0),
    },
    fetchPolicy: "no-cache",
    skip: !applicationPk || !isVisible,
  });

  const { t } = useTranslation();

  const data = "reservationPk" in props ? dataReservation : dataApplication;
  const isLoading = "reservationPk" in props ? isReservationLoading : isApplicationLoading;
  const error = "reservationPk" in props ? errorReservation : errorApplication;

  const user = getUser(data);
  const dateOfBirth = user?.dateOfBirth;

  const hideLabel = t("reservation:hideBirthDate");
  const showLabel = t("reservation:showBirthDate");

  return (
    <Flex $gap="2-xs" $direction="row">
      {isLoading ? (
        <span>{t("common:loading")}</span>
      ) : error != null ? (
        <span>{t("common:error")}</span>
      ) : (
        <>
          {isVisible ? (
            <span>{dateOfBirth ? formatDate(parseApiDate(dateOfBirth)) : "-"}</span>
          ) : (
            <span>XX.XX.XXXX</span>
          )}
          <Button type="button" onClick={() => setIsVisible(!isVisible)}>
            {isVisible ? hideLabel : showLabel}
          </Button>
        </>
      )}
    </Flex>
  );
}
