# OPS-16 · OPS: Maksullinen hakukierros, jonka tulokset on lähetetty, testiympäristöön

Testiympäristöön tarvitaan maksullinen hakukierros, jonka tulokset on lähetetty, ja maksullinen jaettu hakemus testikäyttäjälle.
E2E-1 ja käsin testaus tarvitsevat sen.

### Taustaa

* PR [#3002](https://github.com/City-of-Helsinki/tilavarauspalvelu-core/pull/3002) lisää komennon `create_manual_test_data`.
  Sillä on maksulliset kierrokset `open-paid` ja `paid-in-allocation`, mutta ei kierrosta, jonka tulokset on lähetetty.
* E2E-testidata tehdään REST-näkymällä `v1/create_robot_test_data/` ([config/urls.py:91](../../../backend/config/urls.py#L91)).
  PR #3002 muuttaa sitä niin, että se jättää käsin testauksen kierrokset rauhaan.

### Toteutus

* Selvitetään, laajennetaanko `create_manual_test_data`a, E2E-testidataa vai molempia.
* Maksullinen kierros, jossa allokaatio on tehty, reservation seriesit on luotu ja tulokset on lähetetty.
* Kierroksella on BE-1:n vahvistuksen määräaika ja subscriptionin merchant.
* Testikäyttäjällä on maksullinen jaettu hakemus, joka vaatii vahvistuksen.
* Data voidaan nollata, jotta vahvistuksen voi testata uudelleen.

### Valmis, kun

* Kierros on testiympäristössä, ja E2E-1 voi käyttää sitä.
* Ohje datan tekemiseen ja nollaamiseen on kirjattu.

### Riippuvuudet

* Odottaa: [BE-1](BE-1.md), PR #3002
* Estää: [E2E-1](E2E-1.md)
