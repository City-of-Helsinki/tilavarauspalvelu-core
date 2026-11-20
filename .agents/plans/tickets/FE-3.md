# FE-3 · FE: Vahvistuksen tila käsittelijän hakemuslistassa

Käsittelijä näkee kierroksen hakemuslistasta, mitkä maksulliset hakemukset on vahvistettu ja mitkä eivät.

### Taustaa

* Kierroksen hakemuslista on staff UI:n komponentissa `ApplicationsTable`
  ([ApplicationsTable.tsx](../../../frontend/apps/staff/src/lib/application-rounds/%5Bid%5D/ApplicationsTable.tsx)).
  Suodattimet ovat tiedostossa `Filters.tsx` samassa kansiossa.
* BE-1 antaa API:in, vaatiiko hakemus vahvistuksen, ja kierroksen määräajan. BE-2 antaa vahvistuksen tilan ja ajan.
* Julkaisussa 2 käsittelijä peruu vahvistamattomat hakemukset käsin (OPS-8). Hän tarvitsee listan niistä.

### Toteutus

* Hakemuslistaan sarake vahvistuksen tilalle: ei vaadi vahvistusta, vahvistamaton, vahvistettu.
* Suodatin, jolla saa vain vahvistamattomat maksulliset hakemukset.
* Kierroksen sivulla näkyy vahvistuksen määräaika, jos kierroksella on maksullisia yksiköitä.
* Tekstit suomeksi, ruotsiksi ja englanniksi.

### Valmis, kun

* Käsittelijä löytää kierroksen vahvistamattomat maksulliset hakemukset suodattimella.
* Maksuttoman kierroksen lista näyttää samalta kuin nyt.
* Yksikkötestit kattavat kolme tilaa ja suodattimen.

### Riippuvuudet

* Odottaa: [BE-1](BE-1.md), [BE-2](BE-2.md)
* Estää: [UX-4](UX-4.md), [OPS-8](OPS-8.md)
