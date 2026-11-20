# OPS-14 · OPS: Maksullisten ja maksuttomien vuorojen hakemuksen vahvistus

Päätetään, miten hakemus vahvistetaan, kun siinä on sekä maksullisia että maksuttomia vuoroja, ja mitä maksuttomille vuoroille tapahtuu.

### Taustaa

* Julkaisu 1 estää kierrokset, joissa on sekä maksullisia että maksuttomia yksiköitä (BE-1).
* Tuoteomistaja kertoi 24.11.2026, että tällainen kierros tulee keväällä 2027. Puuttuva vahvistus ei saa koskaan vaikuttaa maksuttomiin vuoroihin.
* Vaihtoehdot palaverista 24.11.2026:
  * Vain maksulliset varaukset perutaan, ja maksuttomat jäävät. Vaatii omat viestit asiakkaalle.
  * Asiakas vahvistaa kaiken tai ei mitään.
* TILA-4445 kysyy myös: entä jos yhdellä osiolla on sekä maksullisia että maksuttomia tiloja?

### Päätettävät asiat

* Mitä vahvistamattoman hakemuksen maksuttomille vuoroille tapahtuu määräajan jälkeen.
* Miten osio, jossa on sekä maksullisia että maksuttomia tiloja, käsitellään.
* Mitä asiakkaalle kerrotaan sähköpostissa ja hakemuksen sivulla.

### Valmis, kun

* Tuoteomistaja on päättänyt säännöt kirjallisesti.

### Riippuvuudet

* Odottaa: -
* Estää: [BE-18](BE-18.md)
