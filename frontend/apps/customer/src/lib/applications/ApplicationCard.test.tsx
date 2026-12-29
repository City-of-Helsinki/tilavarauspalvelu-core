import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, test, expect, vi, beforeEach } from "vitest";
import { ApplicationStatusChoice } from "@gql/gql-types";
import type { ApplicationCardFragment } from "@gql/gql-types";
import { ApplicationCard } from "./ApplicationCard";

const mockCancelApplicationMutation = vi.fn();

vi.mock("@gql/gql-types", async (importOriginal) => ({
  ...(await importOriginal()),
  useCancelApplicationMutation: () => [mockCancelApplicationMutation, { loading: false }],
}));

vi.mock("@/modules/urls", () => ({
  getApplicationPath: vi.fn((pk, page) => `/applications/${pk}/${page}`),
}));

vi.mock("ui/src/components/statuses", () => ({
  ApplicationStatusLabel: ({ status }: { status: ApplicationStatusChoice }) => (
    <span>
      {"ApplicationStatusLabel: "}
      {status}
    </span>
  ),
}));

vi.mock("ui/src/components/ConfirmationDialog", () => ({
  ConfirmationDialog: ({ isOpen, heading, onAccept }: { isOpen: boolean; heading: string; onAccept: () => void }) =>
    isOpen ? (
      <div>
        {heading}
        <button type="button" onClick={onAccept}>
          {"accept"}
        </button>
      </div>
    ) : null,
}));

const mockDisplayError = vi.fn();
vi.mock("ui/src/hooks", () => ({ useDisplayError: () => mockDisplayError }));

function createMockApplication(overrides: Partial<ApplicationCardFragment> = {}): ApplicationCardFragment {
  return {
    id: "app-1",
    pk: 1,
    status: ApplicationStatusChoice.Draft,
    updatedAt: "2026-01-01T10:00:00Z",
    applicationRound: {
      id: "round-1",
      nameFi: "Test Round",
      nameEn: "Test Round",
      nameSv: "Test Round",
    },
    organisationName: null,
    applicantType: "INDIVIDUAL",
    contactPersonFirstName: "John",
    ...overrides,
  } as ApplicationCardFragment;
}

describe("ApplicationCard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  test("renders application card with application round name", () => {
    const mockApplication = createMockApplication();

    render(
      <MockedProvider>
        <ApplicationCard application={mockApplication} onCancelled={vi.fn()} />
      </MockedProvider>
    );

    expect(screen.getByText("Test Round")).toBeInTheDocument();
  });

  test("renders applicant type", () => {
    const mockApplication = createMockApplication();

    render(
      <MockedProvider>
        <ApplicationCard application={mockApplication} onCancelled={vi.fn()} />
      </MockedProvider>
    );

    expect(screen.getByText(/reserveeTypes.labels/)).toBeInTheDocument();
  });

  test("renders status label", () => {
    const mockApplication = createMockApplication();

    render(
      <MockedProvider>
        <ApplicationCard application={mockApplication} onCancelled={vi.fn()} />
      </MockedProvider>
    );

    expect(screen.getByText(`ApplicationStatusLabel: ${ApplicationStatusChoice.Draft}`)).toBeInTheDocument();
  });

  test("renders view button", () => {
    const mockApplication = createMockApplication();

    render(
      <MockedProvider>
        <ApplicationCard application={mockApplication} onCancelled={vi.fn()} />
      </MockedProvider>
    );

    expect(screen.getByText("applicationCard:view")).toBeInTheDocument();
  });

  test("renders edit and cancel buttons when application is editable", () => {
    const mockApplication = createMockApplication({ status: ApplicationStatusChoice.Draft });

    render(
      <MockedProvider>
        <ApplicationCard application={mockApplication} onCancelled={vi.fn()} />
      </MockedProvider>
    );

    expect(screen.getByRole("button", { name: "common:cancel" })).toBeInTheDocument();
    const editLink = screen.getByRole("link", { name: /common:actions.edit/i });
    expect(editLink).toHaveAttribute("href", "/applications/1/page1");
  });

  test("disables cancel button when application is not editable", () => {
    const mockApplication = createMockApplication({ status: ApplicationStatusChoice.Handled });

    render(
      <MockedProvider>
        <ApplicationCard application={mockApplication} onCancelled={vi.fn()} />
      </MockedProvider>
    );

    const cancelButton = screen.getByRole("button", { name: "common:cancel" });
    expect(cancelButton).toBeDisabled();
  });

  test("cancels the application and calls onCancelled", async () => {
    const onCancelled = vi.fn();
    mockCancelApplicationMutation.mockResolvedValue({ data: { cancelApplication: { pk: 1 } } });
    render(
      <MockedProvider>
        <ApplicationCard application={createMockApplication()} onCancelled={onCancelled} />
      </MockedProvider>
    );

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "common:cancel" }));
    await user.click(screen.getByRole("button", { name: "accept" }));

    await waitFor(() => expect(onCancelled).toHaveBeenCalled());
    expect(mockDisplayError).not.toHaveBeenCalled();
  });

  test("shows the mutation error with displayError when the cancel fails", async () => {
    const onCancelled = vi.fn();
    const error = new Error("cancel failed");
    mockCancelApplicationMutation.mockRejectedValue(error);
    render(
      <MockedProvider>
        <ApplicationCard application={createMockApplication()} onCancelled={onCancelled} />
      </MockedProvider>
    );

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "common:cancel" }));
    await user.click(screen.getByRole("button", { name: "accept" }));

    await waitFor(() => expect(mockDisplayError).toHaveBeenCalledWith(error));
    expect(onCancelled).not.toHaveBeenCalled();
  });
});
