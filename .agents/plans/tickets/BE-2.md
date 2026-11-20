# BE-2 · BE: `ApplicationSubscription`-malli ja vahvistus, kun subscription on luotu

Hakemuksen subscriptionille tehdään uusi malli `ApplicationSubscription`. Yksi action merkitsee maksullisen hakemuksen vahvistetuksi ja lähettää Varaamon vahvistussähköpostin.
Mockin kassa (BE-4) ja oikea webhook (BE-3) käyttävät molemmat tätä actionia.

### Taustaa

* Yksittäisvaraukset maksetaan `PaymentOrder`illa. Sillä on one-to-one-yhteys varaukseen
  ([payment_order/model.py:35](../../../backend/tilavarauspalvelu/models/payment_order/model.py#L35)).
  `remote_id` on verkkokaupan `orderId`. Mallilla on kiinteä hinta ja maksettu-tila.
* Kausivarauksissa on yksi subscription hakemusta kohden ja yksi uusintatilaus kuukaudessa.
* Yksittäisvarauksissa yhteinen askel on `PaymentOrder.actions.complete_payment`
  ([payment_order/actions.py:123](../../../backend/tilavarauspalvelu/models/payment_order/actions.py#L123)).
  Payment-webhook ja mockin kassa kutsuvat molemmat sitä.
* Päätökset: tilauksella ei ole rivejä. Tilaus tallentaa merchantin, jolla se luotiin. Uusinnat käyttävät sitä, vaikka kierroksen merchant muuttuisi.
* Päätös 24.11.2026: Varaamo lähettää oman vahvistussähköpostin. Verkkokauppa lähettää lisäksi tilaussopimuksen.

### Toteutus

* Uusi malli `ApplicationSubscription` (päätös 1.12.2026). `PaymentOrder` ei sovi:
  * `clean()` vaatii `price_net >= 0.01`. Tilauksella ilman rivejä ei ole hintaa.
  * `PENDING`-tila vaatii `handled_payment_due_by`:n, ja vanhenemisen taustatehtävät käyttävät yksittäisvarausten 10 minuutin logiikkaa.
  * Yksi rivi elää koko kauden. Julkaisun 3 kuukausittaiset uusinnat ovat erillisiä verkkokaupan tilauksia (BE-8, BE-11).
* Mallin kentät: hakemus (one-to-one), verkkokaupan order ID, checkout URL, tila, kieli, merchant, verkkokaupan subscription ID ja vahvistuksen aika.
* Malli on ainoa vahvistuksen tilan lähde. Hakemukselle ei tule omaa kenttää.
* Hakemuksen GraphQL-nodeen vahvistuksen tila ja aika mallista.
* Action `ApplicationSubscription`ille, joka:
  * asettaa vahvistuksen ajan ja tilan,
  * tallentaa verkkokaupan subscription ID:n,
  * lähettää vahvistussähköpostin taustatehtävänä.
* Action on idempotentti. Toinen kutsu vahvistetulle hakemukselle ei muuta mitään eikä lähetä toista sähköpostia.
* Action hylkää hakemuksen, joka ei vaadi vahvistusta, ja kirjaa sen lokiin.
* Uusi sähköpostityyppi templateineen suomeksi, ruotsiksi ja englanniksi. Sähköposti lisätään Django adminin sähköpostitesteriin.
  Aloitetaan luonnostekstillä. UX-2 antaa lopullisen tekstin.

### Ei tässä tiketissä

* Tilauksen luonti ja vahvistusaskel: BE-4.
* Webhookin endpoint: BE-3.

### Valmis, kun

* Malli ja migraatio ovat olemassa.
* Maksullinen hakemus näkyy API:ssa vahvistamattomana, kunnes action on ajettu.
* Actionin jälkeen API näyttää hakemuksen vahvistettuna, ja asiakas saa vahvistussähköpostin.
* Testit kattavat ensimmäisen kutsun, toisen kutsun ja maksuttoman hakemuksen.

### Riippuvuudet

* Odottaa: [BE-1](BE-1.md)
* Estää: [BE-3](BE-3.md), [BE-4](BE-4.md), [FE-3](FE-3.md), [BE-7](BE-7.md), [BE-8](BE-8.md), [BE-14](BE-14.md)
* Liittyy: [UX-2](UX-2.md) (sähköpostin teksti)
