# Backend GDPR

Rules for personal data in the database. They apply when you add or change a model, a field or a relation,
and when you review such a change.

When a user asks for erasure, or is inactive for too long, `UserActions.anonymize` in
`backend/tilavarauspalvelu/models/user/actions.py` removes their personal data.
The kept rows must be **anonymous**, not **pseudonymous**. See `Legal background`.

## Review

Do these steps for the review target. The review is done when every new or changed model, field and
relation to `User` has a finding or passes every rule below.

1. List every new or changed model, concrete field and relation in the target. Include models from new
   third-party apps and auto-created many-to-many tables.
2. For each item, check the rules in `Rules`.
3. Report each failed rule as a finding. Name the model, the field and the rule.

## Rules

### Classification

`backend/tilavarauspalvelu/services/personal_data.py` puts every model in one group:

- `ANONYMIZED_MODELS`: rows are kept. Each field is in `personal_fields` or in `other_fields`.
- `DELETED_MODELS`: rows are deleted with the user.
- `SHORT_LIVED_MODELS`: a retention rule deletes the rows soon after they are made.
- `MODELS_WITHOUT_PERSONAL_DATA`: the model has no personal data.

`tests/test_actions/test_anonymization.py` fails when a model or a field is missing from the lists.
The test cannot tell whether the group is correct. The review must check that.

- A field is personal when it can identify a person, alone or together with other kept fields.
  Examples: names, emails, phone numbers, addresses, birth dates, IP addresses, business IDs of sole traders,
  external IDs that another system links to a person, and free text.
- Free text is always personal. Users and staff write names and contact details into any text field.
- Put a personal field in `personal_fields`, and change `UserActions.anonymize` to replace or clear it.
- A new personal field must also be handled in `scrub_database_copy` in `backend/tilavarauspalvelu/services/database_copy.py`.
- Clear an email field. A placeholder address can receive the emails that the service sends to the field.
  A model with personal data cannot be in `MODELS_WITHOUT_PERSONAL_DATA`.
- An identifier that stays the same for one person is personal, even when it is random.
  It makes the rows of that person **linkable**. Examples: `User.tvp_uuid`, a user foreign key and an external user ID.

### Relations to `User`

The kept rows of one person must not point to one row that is only theirs. That makes the rows **linkable**,
so they are **pseudonymous** and still personal data. So `anonymize` deletes the user row.
It moves the kept rows to the shared anonymized user from `User.objects.get_anonymized_user()`.

Each relation to `User` must use one of these:

- `on_delete=models.SET_NULL`.
- `on_delete=models.CASCADE`, and the model is in `DELETED_MODELS`.
- The field is in `personal_fields`, and `UserActions.move_user_rows_to_anonymized_user` moves it to the
  anonymized user. Use this for `PROTECT` relations on rows that must be kept, such as reservations.

Code that reads the owner of a kept row must handle the anonymized user. It has no email, no profile and no roles.
`ANONYMIZED_USER_USERNAME` in `backend/tilavarauspalvelu/constants.py` identifies it.

### Audit logs

The auditlog `LogEntry` copies field values into `changes` and the object `__str__` into `object_repr`.
The resilient logger (`RESILIENT_LOGGER` in `backend/config/settings.py`) sends each row to Elasticsearch.
Its `clear_sent_entries` job then deletes the sent rows from the database.
So the database keeps only a short buffer, and the long-term audit log is in Elasticsearch.
`anonymize` cleans the rows in the buffer. A row that is not sent yet reaches Elasticsearch without personal data.

- A new personal field on an audited model must also be in `personal_fields`.
  `anonymize` removes those keys from `changes` of the user's objects.
- A new audited model with personal data needs its rows added to `UserActions.anonymize_user_audit_logs`
  and to `UserActions.log_anonymization`.
- `anonymize` changes rows with bulk writes, which write no audit log. `log_anonymization` writes one log row
  for each changed object. The row names the fields in `additional_data` and has no values.
- The Django admin `LogEntry` copies `__str__` into `object_repr`, and the `__str__` of inline objects into
  `change_message`. A new admin page or inline for a model with personal data needs its rows added to
  `UserActions.anonymize_user_audit_logs`.
- Check that a new `__str__` on an audited model has no personal data. If it has, the log rows of other users keep it.

### Statistics

`ReservationStatistic` is kept for 5 years for reports. A new statistic column must not hold a per-person value.
Fields that `anonymize` changes on a reservation must also change on its statistic.

## Legal background

Checked on 2026-12-16. Varaamo's privacy statement uses a contract as the legal basis
([privacy statement, 16 May 2024](https://www.hel.fi/static/liitteet-2019/Kaupunginkanslia/Rekisteriselosteet/Kuva/Customer%20data%20file%20of%20the%20Varaamo%20premises%20reservation%20service.pdf)).
It also says that the statistics have no personal data.

### Anonymous and pseudonymous

- Personal data is any information about an identified or **identifiable** person ([GDPR Art. 4(1)](https://gdpr-info.eu/art-4-gdpr/)).
- **Pseudonymous** data can be linked to a person with extra information, such as an ID mapping, a log or a backup.
  It is still personal data ([Art. 4(5)](https://gdpr-info.eu/art-4-gdpr/), [Recital 26](https://gdpr-info.eu/recitals/no-26/)).
  Replacing a name with a stable ID is pseudonymization, not anonymization.
- **Anonymous** data cannot be linked to a person by any means "reasonably likely to be used" by us or by anyone else.
  The GDPR does not apply to it ([Recital 26](https://gdpr-info.eu/recitals/no-26/)).
- If we keep the extra information that links a row to a person, the row is pseudonymous for us
  ([CJEU C-413/23 P EDPS v SRB, 2025, paras 76-77](https://eur-lex.europa.eu/case/EN/C_413_23_P)).

Anonymous data must pass three tests ([WP29 Opinion 05/2014](https://ec.europa.eu/justice/article-29/documentation/opinion-recommendation/files/2014/wp216_en.pdf),
[EDPB Guidelines 02/2026 draft](https://www.edpb.europa.eu/system/files/2026-07/edpb_guidelines_202602_anonymisation_v1_en_0.pdf)):

- **Singling out**: you cannot pick out the records of one person.
- **Linkability**: you cannot link two records of the same person.
- **Inference**: you cannot deduce a fact about a person with high probability.

The EDPB found that many controllers use "basic pseudonymisation or partial masking" in place of deletion,
and that this does not meet the GDPR ([EDPB CEF 2025 report on erasure](https://www.edpb.europa.eu/system/files/2026-02/edpb_cef-report_2025_right-to-erasure_en.pdf), p. 22).

### Right to erasure

- Personal data must be erased without undue delay when it is no longer necessary ([Art. 17(1)](https://gdpr-info.eu/art-17-gdpr/)).
  The deadline is one month, and it can be extended by two months ([Art. 12(3)](https://gdpr-info.eu/art-12-gdpr/)).
- The exceptions in [Art. 17(3)](https://gdpr-info.eu/art-17-gdpr/) allow keeping data only "to the extent necessary".
  They apply field by field, not row by row.
- Statistics must use data that does not identify people when they can ([Art. 89(1)](https://gdpr-info.eu/art-89-gdpr/)).
- The name of a company or an association is not personal data ([Recital 14](https://gdpr-info.eu/recitals/no-14/)).
  A sole trader (toiminimi) is not a legal person, so their business name and business ID are personal data.
  Contact persons of any organisation are personal data.
- IP addresses are personal data ([CJEU C-582/14 Breyer](https://cms.law/en/aut/legal-updates/are-dynamic-ip-addresses-personal-data-europe-s-highest-court-says-they-are-in-certain-circumstances)).
- Recipients of the data must be told about the erasure ([Art. 19](https://gdpr-info.eu/art-19-gdpr/)).
- Backups do not have to be edited. The erasure must be done again when a backup is restored
  ([EDPB CEF 2025 report](https://www.edpb.europa.eu/system/files/2026-02/edpb_cef-report_2025_right-to-erasure_en.pdf), pp. 20-21).

### Finnish law

- Authorities must keep logs of the use of their information systems
  ([Tiedonhallintalaki 906/2019, 17 §](https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute-consolidated/2019/906/fin@)).
  So `anonymize` keeps the audit log rows and removes only the personal data in them.
- When no law sets a retention period, the authority sets it. After it ends, the data must be archived or destroyed
  ([Tiedonhallintalaki 21 §](https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute-consolidated/2019/906/fin@)).
  The City sets the retention of the audit log in Elasticsearch.

## Known gaps

- `BEHALF` reservations do not link to the customer, so `anonymize` cannot find them (TILA-4885).
- A restored backup brings back the users that were anonymized after the backup was made (TILA-4886).
- Audit log rows that were sent to Elasticsearch before the anonymization keep their personal data there.
- The orders in Verkkokauppa are not changed.
- `PaymentOrder` keeps the Verkkokauppa IDs, such as `remote_id`, and `Reservation` keeps `ext_uuid`.
  Each ID links one row to an order in Verkkokauppa, which has the customer's data. Verkkokauppa owns that link.
