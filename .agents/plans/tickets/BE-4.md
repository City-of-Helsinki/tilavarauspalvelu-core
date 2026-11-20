# BE-4 · BE: Maksullisen hakemuksen vahvistus verkkokaupan mockia vasten

Asiakas painaa vahvista, Varaamo luo tilauksen, ja asiakas siirtyy kassalle.
Kun mock on päällä, kassa on Varaamon mock-sivu. Frontend ja testit voidaan silloin tehdä ennen rajapintasopimusta.

### Taustaa

* BE-2 tekee hakemuksen tilauksen mallin ja vahvistuksen actionin.
* Odottavan varauksen maksulinkki on REST-näkymä `redirect_to_verkkokauppa_for_pending_reservations`
  ([api/rest/views.py:407](../../../backend/tilavarauspalvelu/api/rest/views.py#L407)) osoitteessa `v1/pay_pending_reservation/<pk>/`.
  Se tarkistaa omistajan ja tilan, ja käyttää olemassa olevaa `checkout_url`:ia tai luo tilauksen.
* `create_order_in_verkkokauppa` tarkistaa `MOCK_VERKKOKAUPPA_API_ENABLED`:n ja tekee mock-tilauksen
  ([reservation/actions.py:356](../../../backend/tilavarauspalvelu/models/reservation/actions.py#L356)).
* Mockin kassasivu kutsuu `complete_payment`:ia ja ohjaa osoitteeseen `/success?orderId=…` tai `/reservation/cancel?orderId=…`
  ([mock_verkkokauppa_api/views.py:24](../../../backend/tilavarauspalvelu/api/mock_verkkokauppa_api/views.py#L24)).
* Verkkokaupan tilaus on voimassa, kunnes se maksetaan tai perutaan, tai kunnes `lastValidPurchaseDateTime` menee ohi.
  Kassa näyttää ajastimen vain tästä kentästä.
* Päätökset: tilauksella ei ole rivejä. `lastValidPurchaseDateTime` on kierroksen vahvistuksen määräaika.
* Kassalta palaava sivu hakee tilauksen kyselyllä `order(orderUuid)`. Kysely palauttaa vain tilaukset, joilla on varaus
  ([api/graphql/schema.py:287](../../../backend/tilavarauspalvelu/api/graphql/schema.py#L287)). Hakemuksen tilaus antaa nyt "not found".

### Toteutus

* Vahvistusaskel on REST-ohjaus kuten `pay_pending_reservation`, esim. `v1/confirm_application/<pk>/` (päätös 1.12.2026).
  FE-1 käyttää tavallista linkkiä kuten yksittäisvarauksen maksunappi. Virheet käsitellään `redirect_back_on_error`illa.
* Tarkistukset: käyttäjä omistaa hakemuksen, tulokset on lähetetty, hakemus vaatii vahvistuksen, sitä ei ole vielä vahvistettu, eikä määräaika ole ohi.
* Tilaus tallennetaan BE-2:n `ApplicationSubscription`iin: remote ID, checkout URL, tila, kieli ja kierroksen merchant.
* Toinen klikkaus käyttää samaa tilausta ja checkout URL:ia määräaikaan asti.
* Verkkokauppaa kutsutaan yhden funktion kautta. Kun mock on päällä, funktio palauttaa mock-tilauksen ja mock-kassan URL:n. BE-5 lisää oikean kutsun saman funktion taakse.
* Mockin kassasivu osaa vahvistaa tai keskeyttää hakemuksen tilauksen. Vahvistus kutsuu BE-2:n actionia.
* Kassalta palaavalle sivulle (FE-2): kysely löytää myös hakemuksen tilauksen order ID:llä ja kertoo, onko se varauksen vai hakemuksen tilaus.
  Hakemuksen tilauksen palauttaa vain hakemuksen omistajalle.

### Ei tässä tiketissä

* Oikea verkkokaupan kutsu: BE-5.
* Tilauksen peruutus määräajan jälkeen: OPS-8 ja BE-7.

### Valmis, kun

* Mock päällä asiakas voi vahvistaa maksullisen hakemuksen API:n kautta, ja hakemus on vahvistettu.
* Toinen klikkaus ennen kassan loppuunvientiä käyttää samaa tilausta.
* Tarkistukset palauttavat selkeät virheet.
* Testit kattavat onnistumisen, keskeytyksen ja jokaisen tarkistuksen.
* Kysely order ID:llä palauttaa hakemuksen tilauksen sen omistajalle, ja varausten tilaukset toimivat kuten ennen.

### Riippuvuudet

* Odottaa: [BE-1](BE-1.md), [BE-2](BE-2.md)
* Estää: [BE-5](BE-5.md), [FE-1](FE-1.md), [FE-2](FE-2.md), [BE-17](BE-17.md)
