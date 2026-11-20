# BE-8 · BE: Laskutettujen varausten kirjanpito

Varaamo tallentaa, mitkä varaukset on laskutettu millä laskulla. Laskurivit (BE-9), API (BE-12) ja hyvitykset (BE-16) käyttävät tätä.

### Taustaa

* Yksi hakemus on yksi `ApplicationSubscription` (BE-2). Verkkokauppa tekee siitä uusintatilauksen jokaiselle laskulle.
* Varauksen hinta on sen hintariveillä (`ReservationPriceLine`,
  [reservation_price_line/model.py](../../../backend/tilavarauspalvelu/models/reservation_price_line/model.py)).
  TILA-4594:n jälkeen jokaisella hintarivillä on oma verkkokaupan tuote.
* Verkkokauppa ei tiedä, milloin SAP merkitsee laskun maksetuksi. Varaamo voi näyttää vain, onko varaus laskutettu.

### Toteutus

* Uusi malli yhdelle laskulle, esim. `ApplicationSubscriptionInvoice`: `ApplicationSubscription`, `invoicingDate`, verkkokaupan uusintatilauksen ID (jos saatavilla) ja luontiaika.
* Linkki varauksesta tai hintarivistä laskuun. Yksi varaus laskutetaan vain kerran.
* Tietokannan rajoite estää saman varauksen kaksi laskua.

### Valmis, kun

* Malli ja migraatio ovat olemassa.
* Saman varauksen toista laskutusta ei voi tallentaa.

### Avoimet kysymykset

* Linkitetäänkö varaus vai hintarivi? Hintarivi on tarkempi, jos varauksen hinta muuttuu laskutuksen jälkeen (BE-15, BE-16).
* Saako Varaamo uusintatilauksen ID:n? Riippuu OPS-9:stä.

### Riippuvuudet

* Odottaa: [BE-2](BE-2.md)
* Estää: [BE-9](BE-9.md), [BE-12](BE-12.md), [BE-16](BE-16.md)
