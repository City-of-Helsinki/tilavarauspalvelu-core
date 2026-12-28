import { gql } from "@apollo/client";

// All form fields of the application funnel. The stepper and the send button validate the full form.
export const APPLICATION_FORM_FRAGMENT = gql`
  fragment ApplicationForm on ApplicationNode {
    id
    pk
    status
    ...ApplicantFields
    applicationRound {
      id
      ...ApplicationRoundForApplication
      notesWhenApplyingFi
      notesWhenApplyingEn
      notesWhenApplyingSv
    }
    applicationSections {
      id
      pk
      name
      status
      reservationsEndDate
      reservationsBeginDate
      appliedReservationsPerWeek
      reservationMinDuration
      reservationMaxDuration
      ageGroup {
        id
        pk
        minimum
        maximum
      }
      numPersons
      reservationUnitOptions {
        id
        pk
        preferredOrder
        reservationUnit {
          id
          pk
        }
      }
      suitableTimeRanges {
        ...SuitableTime
      }
      purpose {
        id
        pk
        nameFi
        nameEn
        nameSv
      }
      priceOption {
        id
        pk
        nameFi
        nameEn
        nameSv
      }
      sport {
        id
        pk
        nameFi
        nameEn
        nameSv
      }
      sportOther
      participantGender {
        id
        pk
        nameFi
        nameEn
        nameSv
      }
      leagueLevel
      multipleReservationsPerDayWish
    }
  }
`;

export const UPDATE_APPLICATION_MUTATION = gql`
  mutation UpdateApplication($input: ApplicationUpdateMutationInput!) {
    updateApplication(input: $input) {
      pk
    }
  }
`;
