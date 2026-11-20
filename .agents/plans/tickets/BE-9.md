# BE-9 · BE: Hakemuksen laskurivit yhdelle laskutuskaudelle

Funktio palauttaa hakemuksen laskurivit annetulle laskutuspäivälle ja seuraavan laskutuspäivän. BE-11 käyttää tätä.

### Taustaa

* Laskutussäännöt (TILA-4443 ja 7.10.2026 palaveri, katso [suunnitelma](../seasonal-booking-payments.md#billing-rules-varaamo-logic)):
  * Peruttu yksittäinen varaus laskutetaan silti.
  * Jos asiakas peruu kaikki loput varaukset päivästä eteenpäin, niitä ei laskuteta. Laskutus päättyy viimeiseen toteutuneeseen varaukseen.
  * Käsittelijän hylkäämää varausta ei laskuteta.
  * Jos varauksen pituus muuttuu, hinta muuttuu.
  * Lasku sisältää kaikki laskutuspäivään mennessä toteutuneet varaukset, joita ei ole vielä laskutettu.
  * Laskutuspäivän yli siirretty varaus menee seuraavalle laskulle.
* Laskutuspäivä on laskutuskauden viimeisen varauksen päivä. Kausi on kalenterikuukausi (BE-5).
* Kaikki osiot peruttiin kerralla mutaatiolla `cancel_all_application_section_reservations`.
* Rivit käyttävät TILA-4594:n tuotteita.

### Toteutus

* Funktio, joka saa `ApplicationSubscription`in ja laskutuspäivän, ja palauttaa:
  * rivit: jokaisesta laskuttamattomasta, laskutettavasta varauksesta yksi rivi jokaista positiivista hintariviä kohden, tuotteen ID:llä, määrällä, hinnoilla, ALV:llä ja metatiedoilla (varauksen aika ja paikka),
  * seuraavan laskutuspäivän, tai `null`, jos hakemuksella ei ole tulevia laskutettavia varauksia.
* Rivien muoto on sama kuin tilauksen rivien (OPS-9).
* Funktio ei tallenna mitään. BE-11 tallentaa laskutuksen BE-8:n malliin.

### Valmis, kun

* Testit kattavat jokaisen laskutussäännön, tyhjän kuukauden, viimeisen laskun ja kaikkien varausten peruutuksen.
* `null` palautetaan vain, kun tulevia laskutettavia varauksia ei ole. Testi varmistaa, ettei sitä palauteta vahingossa.

### Avoimet kysymykset

* Milloin peruttu yksittäinen varaus laskutetaan: alkuperäisenä päivänä vai peruutuspäivänä?

### Riippuvuudet

* Odottaa: [BE-8](BE-8.md), TILA-4594
* Estää: [BE-11](BE-11.md), [BE-15](BE-15.md)
