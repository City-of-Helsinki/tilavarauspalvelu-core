/**
 * A reservation unit that the admin created. `adminCreatesReservationUnitWithOpeningHours` returns it, and the test
 * passes it to the customer's checks.
 *
 * e.g. name "Uusi yksikkö 2.12. 14.05.33 K7 (AUTOMAATIOTESTI ÄLÄ POISTA)", location "Harakka, piilokoju" and pk 18511
 */
export class NewReservationUnit {
  constructor(
    /**
     * The Finnish name. Its time stamp and random letter and number make it unique,
     * e.g. Uusi yksikkö 2.12. 14.05.33 K7 (AUTOMAATIOTESTI ÄLÄ POISTA)
     */
    readonly name: string,
    /** The unit (toimipiste) that the reservation unit is in, e.g. Harakka, piilokoju */
    readonly location: string,
    /** The pk, e.g. 18511, from the URL of the reservation unit's page in the admin UI */
    readonly pk: string
  ) {}

  /**
   * A step title and a log line show the reservation unit by its name and pk, not as a long JSON object,
   * e.g. Uusi yksikkö 2.12. 14.05.33 K7 (AUTOMAATIOTESTI ÄLÄ POISTA), 18511
   */
  toJSON(): string {
    return `${this.name}, ${this.pk}`;
  }
}
