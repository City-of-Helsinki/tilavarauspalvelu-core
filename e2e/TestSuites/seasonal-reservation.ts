/**
 * A reservation of a section's series in a seasonal application round, as the test expects the series' lists to show
 * it: on the customer's application page and on a reservation's page in the admin UI. The keywords write its date, its
 * time and its status as each list does. `getTheReservationsOfTheHandledRoundSection` returns a section's four dates as
 * reserved ones, `as` gives a reservation with another status, e.g. a date that the round couldn't reserve, and
 * `aWeekLater` gives one a week later, e.g. a date that the admin adds to the series.
 *
 * e.g. on 25.1.2027 from 8 to 10 o'clock, as the round made it
 */
export class SeasonalReservation {
  constructor(
    /** The reservation's day. The time of day isn't used. */
    readonly day: Date,
    /** The hours it begins and ends, e.g. 8 and 10 */
    readonly hours: readonly [number, number],
    readonly status: SeasonalReservationStatus = "reserved"
  ) {}

  /** The date as d.M.yyyy, e.g. 25.1.2027 */
  get date(): string {
    return `${this.day.getDate()}.${this.day.getMonth() + 1}.${this.day.getFullYear()}`;
  }

  /** Whether the reservation is on, so that the customer can cancel it and the admin deny it */
  get isOn(): boolean {
    return this.status === "reserved" || this.status === "moved";
  }

  /** The reservation on the same day with another status, and the hours it was moved to, e.g. as("moved", [13, 15]) */
  as(status: SeasonalReservationStatus, hours = this.hours): SeasonalReservation {
    return new SeasonalReservation(this.day, hours, status);
  }

  /** A reservation a week later, at the same hours and with the same status */
  aWeekLater(): SeasonalReservation {
    const day = new Date(this.day.getFullYear(), this.day.getMonth(), this.day.getDate() + 7);
    return new SeasonalReservation(day, this.hours, this.status);
  }

  /**
   * A step title and a log line show the reservation by its date, hours and status, not as a JSON object,
   * e.g. 1.2.2027 8–10 rejected
   */
  toJSON(): string {
    const [begins, ends] = this.hours;
    const time = `${this.date} ${begins}–${ends}`;
    return this.status === "reserved" ? time : `${time} ${this.status}`;
  }
}

/**
 * What happened to a reservation of the series: "reserved" as the round made it, "rejected" when another reservation
 * had the time so the round couldn't reserve it, "denied" by the admin, "cancelled" by the customer, or "moved" to other
 * hours by the admin. One that the admin adds at other hours than the section's is "moved" too: the lists show it alike.
 */
export type SeasonalReservationStatus = "reserved" | "rejected" | "denied" | "cancelled" | "moved";
