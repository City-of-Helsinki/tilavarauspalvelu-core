# FE-4 · FE: Laskutusnäkymä asiakkaan hakemuksen sivulla

Asiakas näkee hakemuksen sivulla laskutetut ja laskuttamattomat varaukset.

### Taustaa

* Hakemuksen sivu on `pages/applications/[id]/view/index.tsx`. Jaetut vuorot näkyvät komponentissa `ApprovedReservations`
  ([ApprovedReservations.tsx](../../../frontend/apps/customer/src/components/application/ApprovedReservations.tsx)).
* BE-12 antaa tiedot API:in.

### Toteutus

* UX-5:n näkymä BE-12:n tiedoilla.
* Tekstit suomeksi, ruotsiksi ja englanniksi.

### Valmis, kun

* Laskutettu hakemus näyttää laskut ja laskuttamattomat varaukset.
* Hakemus ilman laskuja näyttää samalta kuin ennen.
* Yksikkötestit kattavat nämä tilat.

### Riippuvuudet

* Odottaa: [UX-5](UX-5.md), [BE-12](BE-12.md)
* Estää: [E2E-2](E2E-2.md)
