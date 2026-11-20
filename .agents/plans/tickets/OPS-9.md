# OPS-9 · OPS: Laskurivikutsun rajapintasopimus verkkokaupan kanssa

Saadaan verkkokaupalta laskurivikutsun rajapintasopimus, sen API-token ja uudelleenyritykset 31.1.2027 mennessä.

### Taustaa

* Ehdotuksemme on esityksen kohdissa 17–19 (`~/Downloads/maksaminen-3-verkkokauppa-rajapinnat.html`).
* Verkkokauppa kertoi 27.11.2026: laskurivit tulevat uudella asetuksella ja uudella payloadilla. Niitä ei ole vielä määritelty.
* Uusinta on KYV-1383. Kuvaus käyttää yhä kenttää `subscriptionEndDate`, jota ei käytetä.

### Pyynnöt

* Asetuksen nimi, pyyntö ja vastaus. Pohjana ehdotuksemme: rivit ja `nextInvoicingDate`, joka on `null` viimeisellä kerralla.
* Tunnistus otsakkeella `webhook-api-key` ja `namespace`. Varaamo vastaa ilman sitä 401.
* Uudelleenyritykset: kuinka monta kertaa ja kuinka kauan, kun Varaamo vastaa virheellä.
* Peruutuksen jälkeinen laskutuskierros: mikä `invoicingDate` pyynnössä on, ja tuleeko kutsu ennen `SUBSCRIPTION_CANCELLED`-tapahtumaa vai sen jälkeen.
* Vahvistus, että osto-oikeuden tarkistus pysyy pois päältä, eikä uusi uusinta kutsu sitä.
* Mistä Varaamo tietää, että lasku on tehty: tapahtuma, tilauksen haku vai ei mitään.
* KYV-1383 ja KYV-1447 testiympäristöön 31.3.2027 mennessä.

### Valmis, kun

* Verkkokauppa on vahvistanut tai korjannut esimerkkikutsut kirjallisesti.
* Jokaiseen pyyntöön on vastaus ja päivä.

### Riippuvuudet

* Odottaa: [OPS-2](OPS-2.md)
* Estää: [BE-11](BE-11.md), [OPS-10](OPS-10.md)
