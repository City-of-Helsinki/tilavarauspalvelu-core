# BE-5 · BE: Oikea subscription order verkkokauppaan

Kun mock on pois päältä, BE-4:n vahvistusaskel luo oikean subscription orderin verkkokauppaan.

### Taustaa

* Verkkokaupan clientissa on `create_order`, `get_order` ja `get_payment`
  ([verkkokauppa_api_client.py:99](../../../backend/tilavarauspalvelu/integrations/verkkokauppa/verkkokauppa_api_client.py#L99)).
  Subscription-kutsuja ei vielä ole.
* Yksittäisvarauksen tilauksen parametrit tehdään funktiossa `get_verkkokauppa_order_params`
  ([verkkokauppa/helpers.py:81](../../../backend/tilavarauspalvelu/integrations/verkkokauppa/helpers.py#L81)).
* Verkkokauppa vahvisti 27.11.2026: samat kentät kuin tavallisella tilauksella, ja tilaukselle `type: subscription` ja ensimmäinen `invoicingDate`.
  `subscriptionEndDate`, `periodUnit` ja `periodFrequency` eivät ole käytössä.
* KYV-1382 on masterissa. Experience API validoi `type`:n objektina. Luultavasti merkkijono `"subscription"` hylätään. Pyysimme korjausta (OPS-2).
* Pyysimme verkkokaupalta (OPS-2): tilaus ilman rivejä koko polussa, ja uusi kenttä `merchantId` tilaukselle.
  Nyt rivin merchant tulee tuotteen product mappingista, ja tilaus ilman rivejä jää ilman merchantia.
* Tilaus ilman rivejä kulkee eri polkua kuin tilaus riveillä. Siinä asiakas ja `type` katoavat, ja `invoicingDate` kaataa luonnin (1.12.2026, OPS-2).
  Testataan tämä verkkokaupan testiympäristöä vasten heti, kun he ovat korjanneet sen.

### Toteutus

* Subscription orderin kutsu clientiin OPS-2:n rajapintasopimuksen mukaan.
* Pyyntö hakemuksesta: asiakas, kieli, namespace, `type: subscription`, ensimmäinen `invoicingDate` muodossa `yyyy-MM-dd`,
  `merchantId` `ApplicationSubscription`ilta ja `lastValidPurchaseDateTime` kierroksen määräajasta. Ei rivejä.
* Ensimmäinen `invoicingDate`: ensimmäisen kalenterikuukauden viimeisen varauksen päivä. Kuukausi on ensimmäinen, jossa hakemuksella on varauksia. Julkaisu 3 (BE-9) tekee koko laskutussäännöt. Tässä tarvitaan vain ensimmäinen päivä.
* Vastaus tallennetaan `ApplicationSubscription`ille.
* Verkkokaupan virheet käsitellään kuten yksittäisvarauksissa: selkeä virhe asiakkaalle ja Sentry.

### Valmis, kun

* Mock pois päältä vahvistusaskel luo tilauksen ja palauttaa oikean checkout URL:n.
* Testit käyttävät tallennettuja verkkokaupan vastauksia, myös virhevastausta.
* Verkkokaupan tilauksella on asiakkaan tiedot, `type: subscription` ja oikea `invoicingDate`.

### Riippuvuudet

* Odottaa: [BE-4](BE-4.md), [OPS-2](OPS-2.md), KYV-1382, KYV-1438
* Estää: [OPS-6](OPS-6.md), [E2E-1](E2E-1.md)
