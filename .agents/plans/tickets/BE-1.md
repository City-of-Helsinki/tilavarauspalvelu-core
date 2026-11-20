# BE-1 · BE: Hakukierroksen määräaika ja merchant, maksullisen hakemuksen tiedot API:ssa

Hakukierrokselle tulee vahvistuksen määräaika ja subscriptionin merchant. Kierros, jossa on sekä maksullisia että maksuttomia varausyksiköitä, estetään.
Asiakkaan ja käsittelijän käyttöliittymä näkee, vaatiiko hakemus vahvistuksen, mihin mennessä ja mitä maksulliset vuorot maksavat.
Vahvistuksen tila tulee API:in BE-2:ssa.

### Taustaa

* Päätökset 24.11.2026 ja 27.11.2026:
  * Määräaika on hakukierroksen kenttä. Käsittelijä asettaa sen kierrosta luodessa, ja sitä voi muuttaa myöhemmin.
  * Subscriptionin merchant on hakukierroksen kenttä. Varausyksikön merchantia ei käytetä subscriptionille. Hakija ei näe merchantia.
  * Toistaiseksi estetään kierrokset, joissa on sekä maksullisia että maksuttomia varausyksiköitä. Tuki tulee ennen kevään 2027 kierrosta (OPS-14, BE-18).
* Maauimalakierroksen tulokset lähetetään helmikuussa 2027, viimeistään 28.2.2027. Vahvistuksen määräaikaa ei ole vielä päätetty.
* `Application.status` lasketaan, sitä ei tallenneta ([application/model.py:137](../../../backend/tilavarauspalvelu/models/application/model.py#L137)).
  `RESULTS_SENT` tulee `ApplicationRound.sent_at`:sta.
* Kausivaraukset saavat hintarivit, kun kierros tekee reservation seriesit
  ([application_round/actions.py:107](../../../backend/tilavarauspalvelu/models/application_round/actions.py#L107)).
* `ReservationSeries.total_price` laskee toteutuvien varausten hintarivit yhteen
  ([reservation_series/model.py:199](../../../backend/tilavarauspalvelu/models/reservation_series/model.py#L199)).
* GraphQL:ssä on jo `ReservationSeriesNode.totalPrice` ja `ReservationNode.priceLines`. Hakemuksen ja osion nodeilla ei ole hintoja.

### Toteutus

* `ApplicationRound`-malliin:
  * vahvistuksen määräaika: nullable päivämäärä ja kellonaika, koska `lastValidPurchaseDateTime` tarvitsee kellonajan.
    Adminissa oletuskellonaika on 23:59 Helsingin aikaa.
  * subscriptionin merchant: nullable foreign key `PaymentMerchant`iin.
* Molemmat kentät Django adminiin. Hakukierrokset luodaan ja muutetaan vain siellä (`admin/application_round/`). Kentät voi muuttaa kierroksen luonnin jälkeen.
* Kierroksen tallennus hylätään adminin lomakkeessa (`admin/application_round/form.py`), jos sen varausyksiköissä on sekä maksullisia että maksuttomia. Selkeä virheviesti käsittelijälle.
* Tulosten lähetys (`set_application_round_results_sent`) hylätään, jos kierroksella on maksullisia yksiköitä mutta ei määräaikaa tai merchantia.
* Maksullinen hakemus: hakemus, jonka reservation seriesien hintarivien summa on yli nolla.
* Hakemuksen GraphQL-nodeen: vaatiiko vahvistuksen ja kierroksen määräaika.
* Hinnat API:in sekä hakemukselle yhteensä että jokaiselle osiolle. UX-1 päättää, mitä näytetään, joten FE-1 ei odota päätöstä.
  Käytetään `ReservationSeries.total_price`:a. Näytettävä hinta on arvio ennen vahvistusta. Perutut varaukset jäävät pois, ja se on ok,
  koska asiakas ei ole vielä perunut mitään vahvistushetkellä.

### Ei tässä tiketissä

* Tilauksen malli ja tila: BE-2.
* Vahvistuksen asetus ja vahvistuksen tila API:ssa: BE-2.
* Kierrokset, joissa on sekä maksullisia että maksuttomia yksiköitä: BE-18.

### Valmis, kun

* Kierroksella on määräaika ja merchant, ja niitä voi muuttaa.
* Kierrosta, jossa on maksullisia ja maksuttomia yksiköitä, ei voi tallentaa.
* Maksullisen kierroksen tuloksia ei voi lähettää ilman määräaikaa ja merchantia.
* Maksuton hakemus ei vaadi vahvistusta.
* Maksullinen hakemus vaatii vahvistuksen.
* API antaa hinnan hakemukselle ja jokaiselle osiolle.
* Asiakas näkee kentät vain omista hakemuksistaan. Käsittelijä näkee ne nykyisillä oikeuksilla.

### Riippuvuudet

* Odottaa: -
* Estää: [BE-2](BE-2.md), [BE-4](BE-4.md), [BE-6](BE-6.md), [FE-1](FE-1.md), [OPS-4](OPS-4.md), [OPS-16](OPS-16.md), [FE-3](FE-3.md), [BE-7](BE-7.md), [BE-13](BE-13.md), [BE-14](BE-14.md), [BE-18](BE-18.md)
