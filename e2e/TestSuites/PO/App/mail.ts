import { expect, step, log } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { robot_email_test_tool } from "../../Resources/robot_email_test_tool";
import { CANCELLATION_TEXT_IN_MAIL, CONFIRMATION_TEXT_IN_MAIL } from "../../Resources/texts_FI";
import { ALWAYS_PAID_UNIT } from "../../Resources/variables";

/** An email that a booking gets: its subject, and the texts that it has besides those of every email of the booking. */
export interface ExpectedEmail {
  subject: string;
  texts: string[];
}

/** Checks the emails that the backend sends about a booking. */
export class Mail extends PageObject {
  /** Verify confirmation email contains all required terms */
  @step("mail.Verify Reservation Confirmation Email")
  async verifyReservationConfirmationEmail(reservation_number: string) {
    // Build list of expected terms
    const expected_terms = [
      ALWAYS_PAID_UNIT,
      CONFIRMATION_TEXT_IN_MAIL,
      reservation_number,
      this.state.formattedStarttimeEmail,
      this.state.formattedEndtimeEmail,
    ];

    // The backend sends emails from a background task, so the email cache is checked until the email is there
    await expect(async () => {
      const result = await robot_email_test_tool.verify_reservation_email(reservation_number, expected_terms, false); // No attachment expected
      expect(result, "The confirmation email has all the expected terms").toBe(true);
    }).toPass({ intervals: [5000], timeout: 120_000 });
  }

  /** Verify cancellation email contains all required terms */
  @step("mail.Verify Reservation Cancellation Email")
  async verifyReservationCancellationEmail(reservation_number: string) {
    const expected_terms = [
      ALWAYS_PAID_UNIT,
      CANCELLATION_TEXT_IN_MAIL,
      reservation_number,
      this.state.formattedStarttimeEmail,
      this.state.formattedEndtimeEmail,
    ];

    // The email cache is checked until the email is there, see Verify Reservation Confirmation Email
    await expect(async () => {
      const result = await robot_email_test_tool.verify_reservation_email(reservation_number, expected_terms, false); // No attachment expected
      expect(result, "The cancellation email has all the expected terms").toBe(true);
    }).toPass({ intervals: [5000], timeout: 120_000 });
  }

  /**
   * Checks all the emails of a booking, oldest first. Their subjects must be in the given order. Each email must have
   * the texts of every email, the start and end times that Format Reservation Time For Email Texts And Receipts saves,
   * and its own texts.
   */
  @step("mail.Verify Reservation Emails In Order")
  async verifyReservationEmailsInOrder(
    reservation_number: string,
    texts_in_every_email: string[],
    expected_emails: ExpectedEmail[]
  ) {
    const common_texts = [
      ...texts_in_every_email,
      this.state.formattedStarttimeEmail,
      this.state.formattedEndtimeEmail,
    ];
    // An empty text is in every email, so it would check nothing
    expect(common_texts, "The common texts and the start and end times are set").not.toContain("");

    // The email cache is checked until the emails are there, see Verify Reservation Confirmation Email
    await expect(async () => {
      const emails = await robot_email_test_tool.get_reservation_emails(reservation_number);
      // Each email with the texts it lacks, so that a failure shows every wrong, missing or extra email at once.
      // An email that lacks texts also shows its own text.
      const found = emails.map((email, index) => {
        const missing_texts = [...common_texts, ...(expected_emails[index]?.texts ?? [])].filter(
          (text) => !(email.text_content ?? "").includes(text)
        );
        return missing_texts.length > 0
          ? { subject: email.subject, missing_texts, text: email.text_content }
          : { subject: email.subject, missing_texts };
      });
      expect(found, `The emails of booking ${reservation_number}, oldest first`).toEqual(
        expected_emails.map((email) => ({ subject: email.subject, missing_texts: [] }))
      );
    }).toPass({ intervals: [5000], timeout: 120_000 });
  }

  /** Format reservation times for email verification */
  @step("mail.Format Reservation Time For Email Texts And Receipts")
  async formatReservationTimeForEmailTextsAndReceipts(time_of_reservation: string) {
    // This sets "Alkamisaika: 1.11.2024 klo 11:00" and "Päättymisaika: 1.11.2024 klo 12:00"
    await log('this formats variables "FORMATTED_STARTTIME" and "FORMATTED_ENDTIME"', { level: "DEBUG" });
    await this.pages.dataModification.formatsReservationTimeToStartAndEndTime(time_of_reservation);
  }
}
