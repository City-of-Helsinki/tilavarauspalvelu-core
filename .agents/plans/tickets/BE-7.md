# BE-7 · BE: Vahvistamattomien hakemusten automaattinen peruutus määräajan jälkeen

Taustatehtävä perii määräajan jälkeen vahvistamattomien hakemusten maksulliset varaukset ja verkkokaupan tilaukset, ja kertoo asiakkaalle.

### Taustaa

* Julkaisussa 2 tämä tehdään käsin (OPS-8). Kevään 2027 yleinen kierros on liian suuri käsin tehtäväksi.
* Ajastetut tehtävät ovat tiedostossa `backend/tilavarauspalvelu/tasks.py`. Esimerkiksi `refresh_expired_payments_in_verkkokauppa_task`
  ajetaan viiden minuutin välein `tvp_auto_create_schedule`:lla ([tasks.py:251](../../../backend/tilavarauspalvelu/tasks.py#L251)).
* Clientissa on `cancel_order` ([verkkokauppa_api_client.py:128](../../../backend/tilavarauspalvelu/integrations/verkkokauppa/verkkokauppa_api_client.py#L128)).
* BE-1 tekee määräajan. BE-2 tekee `ApplicationSubscription`in ja vahvistuksen tilan.

### Toteutus

* Ajastettu tehtävä, esim. kerran tunnissa. Se hakee hakemukset, jotka vaativat vahvistuksen, eivät ole vahvistettuja ja joiden kierroksen määräaika on mennyt.
* Jokaiselle hakemukselle:
  * maksulliset varaukset perutaan tai hylätään OPS-8:ssa päätetyllä tavalla,
  * verkkokaupan tilaus perutaan, jos se on olemassa,
  * `ApplicationSubscription` merkitään perutuksi,
  * asiakkaalle lähetetään sähköposti.
* Tehtävä on idempotentti. Toinen ajo ei peru tai lähetä mitään uudelleen.
* Verkkokaupan virhe ei estä varausten peruutusta. Virhe Sentryyn, ja tilaus yritetään perua seuraavalla ajolla.
* Uusi sähköpostityyppi suomeksi, ruotsiksi ja englanniksi, sähköpostitesteriin.

### Valmis, kun

* Määräajan jälkeen vahvistamattomien hakemusten maksulliset vuorot vapautuvat, ja asiakas saa sähköpostin.
* Vahvistettuihin ja maksuttomiin hakemuksiin ei kosketa.
* Testit kattavat määräajan ennen ja jälkeen, vahvistetun hakemuksen, toisen ajon ja verkkokaupan virheen.

### Avoimet kysymykset

* Sähköpostin teksti. Tarvitaanko tälle UX-tiketti?

### Riippuvuudet

* Odottaa: [BE-1](BE-1.md), [BE-2](BE-2.md)
* Estää: -
