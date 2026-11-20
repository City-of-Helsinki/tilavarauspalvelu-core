# FE-5 · FE: Oikea bannerin teksti laskulla maksetulle yksittäisvaraukselle

Laskulla maksetun yksittäisvarauksen banneri sanoo nyt "Varauksesi on maksettu". Lasku ei ole vielä maksettu.

### Taustaa

* Varauksen sivu näyttää `paid`-bannerin, kun tilauksen tila on `PAID` tai `PAID_BY_INVOICE`
  ([pages/reservations/[id]/index.tsx:125](../../../frontend/apps/customer/src/pages/reservations/%5Bid%5D/index.tsx#L125)).
* Teksti on `reservation.json`-tiedoston kohdassa `paid`: "Varauksesi on maksettu."
  ([reservation.json:153](../../../frontend/apps/customer/public/locales/fi/reservation.json#L153)).

### Toteutus

* Oma banneri tilalle `PAID_BY_INVOICE`, esim. "Varauksesi on vahvistettu. Lasku lähetetään sinulle."
* Tekstit suomeksi, ruotsiksi ja englanniksi.

### Valmis, kun

* Laskulla maksettu varaus näyttää oikean tekstin. Verkkomaksu näyttää saman kuin ennen.
* Yksikkötesti kattaa molemmat.

### Riippuvuudet

* Odottaa: -
* Estää: [UX-6](UX-6.md)
