# OPS-11 · OPS: Kuukausilaskun testaus verkkokaupan testiympäristöä vasten

Tarkistetaan, että koko kuukausilasku toimii päästä päähän ennen ensimmäistä laskua toukokuussa 2027.

### Tarkistettavat asiat

Dev- tai testiympäristössä vahvistetulla maksullisella hakemuksella:

* Verkkokauppa kutsuu laskurivit laskutuspäivänä oikealla API-tokenilla.
* Lasku sisältää oikeat rivit ja summat, ja seuraava laskutuspäivä on oikein.
* Tyhjä kuukausi ei tee laskua.
* Viimeinen lasku päättää subscriptionin.
* Kaikkien varausten peruutus: viimeinen lasku ja subscriptionin loppu.
* Toistettu kutsu ei laskuta kahdesti.
* SAP-vienti saa oikean myyntiorganisaation ja tuotteiden tiedot.

### Valmis, kun

* Kaikki kohdat on tarkistettu, ja löydetyt virheet on kirjattu tiketeiksi.
* Tulos on kirjattu epiciin TILA-4432.

### Avoimet kysymykset

* Miten laskutuspäivä saadaan testissä kulumaan? Voiko verkkokauppa käynnistää uusinnan käsin?

### Riippuvuudet

* Odottaa: [BE-11](BE-11.md), [OPS-10](OPS-10.md), KYV-1383, KYV-1447
* Estää: -
