# OPS-15 · OPS: SAP-viennin jako myyntiorganisaation mukaan

Saadaan verkkokaupalta SAP-viennin jako, kun hakemuksessa on yksiköitä eri myyntiorganisaatioista.

### Taustaa

* SAP-vienti tekee yhden myyntitilauksen jokaisesta verkkokaupan tilauksesta. Myyntiorganisaatio, myyntitoimisto ja tilauslaji tulevat ensimmäiseltä riviltä
  (`InvoicingExportService.generateSalesOrderContainer` verkkokaupan coressa).
* Hakemuksessa voi olla yksiköitä eri paikoista. Silloin jokainen lasku menisi ensimmäisen rivin organisaatiolle.
* Maauimalakierroksella on luultavasti yksi myyntiorganisaatio. Tarve tulee kevään 2027 yleiselle kierrokselle.
* Kysyimme tätä esityksen kohdassa 11.
* Verkkokauppa harkitsee myös monen merchantin tukea yhdessä tilauksessa (Slack 30.11.2026).

### Pyynnöt

* SAP-vienti jakaa yhden tilauksen myyntitilauksiksi myyntiorganisaation, myyntitoimiston ja tilauslajin mukaan.
* Vahvistus, että tilauksen merchant voi poiketa tuotteen accountingin merchantista.
* Päätös: monta merchantia tilauksessa vai yksi tilauksen merchant.

### Valmis, kun

* Verkkokauppa on vastannut kirjallisesti, ja muutos on testiympäristössä ennen kevään 2027 kierrosta.

### Riippuvuudet

* Odottaa: [OPS-2](OPS-2.md)
* Estää: -
