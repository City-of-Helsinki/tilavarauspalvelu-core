import { useForm } from "react-hook-form";
import type { SubmitHandler } from "react-hook-form";
import { render, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, test, expect, vi, afterEach, beforeEach } from "vitest";
import { createNodeId } from "ui/src/modules/helpers";
import type { ApplicationReservationUnitListFragment } from "@gql/gql-types";
import { createGraphQLMocks } from "@test/gql.mocks";
import { createMockReservationUnit } from "@test/reservation-unit.mocks";
import { generateNameFragment } from "@test/test.gql.utils";
import type { CreateGraphQLMockProps } from "@test/test.gql.utils";
import { MockedGraphQLProvider } from "@test/test.react.utils";
import { ReservationUnitList } from "./ReservationUnitList";

const { mockedSearchParams, useSearchParams } = vi.hoisted(() => {
  const params = vi.fn();
  return {
    useSearchParams: params,
    mockedSearchParams: params,
  };
});

const { useRouter } = vi.hoisted(() => {
  const mockedRouterReplace = vi.fn();
  return {
    useRouter: () => ({
      replace: mockedRouterReplace,
      query: "",
    }),
    mockedRouterReplace,
  };
});

vi.mock("next/navigation", () => ({
  useSearchParams,
}));

vi.mock("next/router", () => ({
  useRouter,
}));

beforeEach(() => {
  const params = new URLSearchParams();
  params.set("modalShown", false.toString());
  mockedSearchParams.mockReturnValue(params);
});

afterEach(() => {
  vi.clearAllMocks();
});

type CustomRenderProps = {
  nReservationUnits?: number;
  error?: string;
  onSubmit?: (values: FormValues) => void;
} & CreateGraphQLMockProps;

function customRender({
  nReservationUnits = 1,
  onSubmit = vi.fn(),
  error,
  ...mockProps
}: CustomRenderProps): ReturnType<typeof render> {
  const mocks = createGraphQLMocks(mockProps);
  const values: FormValues["reservationUnits"] = Array.from({
    length: nReservationUnits,
  }).map((_, i) => i + 1);
  const applicationRound: ApplicationReservationUnitListFragment = {
    id: createNodeId("ApplicationRound", 1),
    pk: 1,
    ...generateNameFragment("ApplicationRound 1"),
    reservationUnits: values.map((pk) => createMockReservationUnit({ pk })),
  } as const;

  return render(
    <MockedGraphQLProvider mocks={mocks}>
      <WrappedRender
        values={values}
        error={error}
        applicationRound={applicationRound}
        nReservationUnitOptions={nReservationUnits}
        onSubmit={onSubmit}
      />
    </MockedGraphQLProvider>
  );
}

type FormValues = {
  reservationUnits: number[];
};

function WrappedRender({
  values = [],
  nReservationUnitOptions,
  onSubmit,
  ...props
}: Readonly<{
  values?: FormValues["reservationUnits"];
  error?: string;
  nReservationUnitOptions: number;
  onSubmit: SubmitHandler<FormValues>;
  applicationRound: ApplicationReservationUnitListFragment;
}>): React.ReactElement {
  const options = {
    units: [],
    equipments: [],
    intendedUses: [],
    reservationPurposes: [],
    reservationUnitTypes: [],
    ageGroups: [],
    municipalities: [],
  } as const;

  const form = useForm<FormValues>({
    values: {
      reservationUnits: values,
    },
  });
  const { handleSubmit, control } = form;
  // handleSubmit also passes the event, and the mock must get only the data
  const onSubmitWrapper = (data: FormValues) => {
    onSubmit(data);
  };
  return (
    <form noValidate onSubmit={handleSubmit(onSubmitWrapper)}>
      <ReservationUnitList {...props} options={options} control={control} name="reservationUnits" />
      <button type="submit">{"Submit"}</button>
    </form>
  );
}

// These tests can be written without opening the modal by mocking the initial form data
describe("reservation unit list render", () => {
  test("sanity", () => {
    const view = customRender({});
    expect(view.container).toBeDefined();
  });

  test("should always have an info notification", () => {
    const view = customRender({});
    // HDS notification double labels
    const notis = view.getAllByText("reservationUnitList:infoReservationUnits");
    expect(notis.length).toBe(2);
  });

  test("should render one reservation unit card", () => {
    const view = customRender({});
    const deleteButton = view.getByRole("button", {
      name: "reservationUnitList:buttonRemove",
    });
    expect(deleteButton).not.toBeDisabled();
    const cardHeading = view.getByRole("heading", {
      name: "ReservationUnit 1 FI",
    });
    expect(cardHeading).toBeInTheDocument();

    const cardText = view.getByText("Unit 1 FI");
    expect(cardText).toBeInTheDocument();
  });

  // list of reservation units (ordered, with order buttons)
  test("render multiple reservation unit cards", () => {
    const view = customRender({ nReservationUnits: 3 });

    const deleteButtonList = view.getAllByRole("button", {
      name: "reservationUnitList:buttonRemove",
    });
    expect(deleteButtonList.length).toBe(3);
    const cardHeadingList = view.getAllByRole("heading", {
      name: /ReservationUnit \d+ FI/,
    });
    expect(cardHeadingList.length).toBe(3);

    const cardTextList = view.getAllByText(/^Unit \d+ FI/);
    expect(cardTextList.length).toBe(3);
  });

  test("should display error message", () => {
    const view = customRender({ error: "Test error message" });
    const errorMessage = view.getAllByText("Test error message");
    expect(errorMessage).toHaveLength(2); // HDS notification double labels
    // check by test id so the negative test doesn't give false positive
    const errorNotification = view.getByTestId("ReservationUnitList__error");
    expect(errorNotification).toBeInTheDocument();
  });

  test("should not display error message by default", () => {
    const view = customRender({});
    const errorNotification = view.queryByTestId("ReservationUnitList__error");
    expect(errorNotification).not.toBeInTheDocument();
  });
});

describe("up / down buttons", () => {
  test("should be disabled if only one unit is selected", () => {
    const view = customRender({});

    const cardUpButtonList = view.getAllByRole("button", {
      name: "reservationUnitList:buttonUp",
    });
    expect(cardUpButtonList.length).toBe(1);
    expect(cardUpButtonList[0]).toBeDisabled();

    const cardDownButtonList = view.getAllByRole("button", {
      name: "reservationUnitList:buttonDown",
    });
    expect(cardDownButtonList.length).toBe(1);
    expect(cardDownButtonList[0]).toBeDisabled();
  });

  test("should be enabled for the middle unit", () => {
    const view = customRender({ nReservationUnits: 3 });
    const card = view.getByTestId("ReservationUnitList__ordered-reservation-unit-card-2");

    const upButton = within(card).getByRole("button", {
      name: "reservationUnitList:buttonUp",
    });
    expect(upButton).not.toBeDisabled();

    const downButton = within(card).getByRole("button", {
      name: "reservationUnitList:buttonDown",
    });
    expect(downButton).not.toBeDisabled();
  });

  test("move sanity check", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ nReservationUnits: 3, onSubmit });

    const submitButton = view.getByRole("button", { name: "Submit" });
    expect(submitButton).not.toBeDisabled();
    await user.click(submitButton);
    expect(onSubmit).toHaveBeenCalledWith({
      reservationUnits: [1, 2, 3],
    });
  });

  test("should move reservation unit up", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ nReservationUnits: 3, onSubmit });
    const card = view.getByTestId("ReservationUnitList__ordered-reservation-unit-card-2");

    const upButton = within(card).getByRole("button", {
      name: "reservationUnitList:buttonUp",
    });
    expect(upButton).not.toBeDisabled();
    await user.click(upButton);

    const submitButton = view.getByRole("button", { name: "Submit" });
    expect(submitButton).not.toBeDisabled();
    await user.click(submitButton);
    expect(onSubmit).toHaveBeenCalledWith({
      reservationUnits: [2, 1, 3],
    });
  });
});
