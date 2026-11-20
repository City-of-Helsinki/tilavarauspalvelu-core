# OPS-10 · OPS: Laskurivien osoite ja API-token ympäristöihin

Asetetaan BE-11:n osoite ja API-token verkkokauppaan ja Varaamoon testi- ja tuotantoympäristössä.

### Taustaa

* Asetuksen nimi tulee OPS-9:stä. API-token on namespacen asetus `namespaceWebhookAccessToken`.
* Varaamon ympäristöjen asetukset ja salaisuudet ovat infrarepossa `~/Projects/tilavarauspalvelu-pipelines/`.

### Toteutus

* Uusi API-token jokaiselle ympäristölle. Sama arvo Varaamon salaisuuksiin ja verkkokaupan namespacen asetukseen.
* Laskurivien osoite verkkokaupan namespacen asetukseksi.
* Kirjataan ohje: mistä arvot löytyvät, ja miten token vaihdetaan.

### Valmis, kun

* Testiympäristön verkkokauppa saa vastauksen Varaamon testiympäristöstä oikealla tokenilla, ja 401 väärällä.
* Tuotannon arvot on asetettu.
* Ohje on kirjattu.

### Riippuvuudet

* Odottaa: [OPS-9](OPS-9.md), [BE-11](BE-11.md)
* Estää: [OPS-11](OPS-11.md)
