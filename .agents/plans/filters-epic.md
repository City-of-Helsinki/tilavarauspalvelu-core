# Suodattimien laajennus: tiketit (luonnos)

Lähde: `Varaamon vaatimusmäärittelyä.xlsx`, versio 25.11.2026, välilehti "Kaikki tehtävät".
Rivinumerot ovat tämän version mukaiset.
Luonnos käyttää kaikkia suodattimiin liittyviä rivejä.
Kuvaukset ovat Jira wiki markupia. Ne kopioidaan Jiraan sellaisenaan.

Kaikki tiketit luodaan olemassa olevan epicin TILA-4434 "Suodattimet 3.0" alle (`--parent TILA-4434`).
Kaikille tarpeille luodaan uudet tiketit. Olemassa olevat tiketit, kuten TILA-4488, jäävät ennalleen.

## Mukana olevat vaatimusrivit

| Rivi | Työpaketti | Kuka | Tarve | Prio | Kesä 2027 | Talvi 27-28 | Tiketit |
|---|---|---|---|---|---|---|---|
| 20 | Suodattimet | Asiakas | Tilahaku: hinta, lajisoveltuvuus, sijainti, koko, pintamateriaali | 1 | kyllä | kyllä | B0, B1, B2, B3, B4. Pintamateriaali: C1–C5 |
| 98 | Suodattimet | Pääkäyttäjä | Uudet tietokentät ja suodattimet tiloille | 2 | ei | ei | C1, C2, C3, C4, C5 |
| 30 | Omien varausten hallinta | Asiakas | Omat varaukset: pvm, viikonpäivä, kellonaika, toimipiste, tila, laji, hinta, kohderyhmä, status | 1 | ei | ei | E1, E2 |
| 27 | Omien varausten hallinta | Asiakas | Omat hakemukset: toimipiste, varausyksikkö, status, aikaleima | 1 | ei | ei | E1, E3 |

## Rajattu pois

Tämä suunnitelma kattaa vain asiakkaan käyttöliittymän suodattimet.
Rivi 98 on pääkäyttäjän rivi, mutta se on mukana, koska sen suodattimet näkyvät asiakkaan tilahaussa.
Näille suodattimiin liittyville riveille ei tehdä tikettejä.

| Rivi | Työpaketti | Tarve | Syy |
|---|---|---|---|
| 49 | Suodattimet | Asiakas löytää vapaat ajat suodattimilla | Valmis. Status on "Ok". Vapaita aikoja voi jo etsiä suodattimilla, kalenterista ja pikavarauskomponentilla. |
| 13 | Jakotyökalu | Jakotyökalun suodattimet: laji, sarjataso, myöhemmin aktiiviharrastajat | Käsittelijän käyttöliittymä. |
| 99 | Jakotyökalu | Jakotyökalun kalenteri ja varauskortti noudattavat suodattimia | Käsittelijän käyttöliittymä. |
| 17 | Suodattimet | Varaus- ja hakemuslistat: laji, hakijatyyppi, kohderyhmä, varausyksikkö | Käsittelijän käyttöliittymä. |
| 52 | Suodattimet | Hakukierroksen hakemukset: toimipisteen ja varausyksikön tekstihaku | Käsittelijän käyttöliittymä. |

## Nykytila koodissa

- Laji (`sport`, `sport_other`), sarjataso (`league_level`) ja sukupuoli (`participant_gender`) ovat jo `ApplicationSection`-mallissa mainissa (TILA-4702). GraphQL API palauttaa ne, ja API:ssa on lajilistan kysely `sports`.
- `ReservationUnitFilterSet` suodattaa jo `surface_area_gte` ja `surface_area_lte`. Asiakkaan hakulomakkeessa ei ole kokosuodatinta.
- `ReservationUnit`-mallissa ei ole hintasuodatinta, lajisoveltuvuutta, pintamateriaalia eikä sijaintitietoa.
- Varusteet (`Equipment`, `EquipmentCategory`) ovat lähin olemassa oleva malli rivin 98 tietokentille. Pääkäyttäjä hallinnoi varustelistaa, varausyksikkö viittaa varusteisiin, ja `ReservationUnitFilterSet` suodattaa `equipments`-kentällä. Varusteilla ei kuitenkaan ole arvoa, kuten leveyttä metreinä.
- `ReservationFilterSet` suodattaa jo päivämäärävälin, toimipisteen, varausyksikön, hinnan ja tilan (`state`) mukaan. Siinä ei ole suodatinta lajille, hakijatyypille (`reservee_type`), kohderyhmälle (`age_group`), viikonpäivälle eikä kellonajalle.
- `ApplicationFilterSet` suodattaa jo hakijatyypin, toimipisteen ja statuksen mukaan. Siinä ei ole suodatinta lajille, kohderyhmälle, varausyksikölle eikä lähetysajalle.
- `ApplicationSectionFilterSet` suodattaa jo `age_group`- ja `reservation_unit`-kentillä.
- Asiakkaan sivuilla "Omat varaukset" ja "Omat hakemukset" ei ole suodattimia.

---

## Aikataulu ja riippuvuudet

- Kesän 2027 ja talvikauden 27-28 käyttöönottoon tarvitaan: asiakkaan tilahaku (rivi 20).
- Tilahaun kokonaisuuden selvitys (B0) on ennen tilahaun muita tikettejä. Se pitää aloittaa ajoissa, koska tilahaku tarvitaan jo kesän 2027 käyttöönottoon.
- Pääkäyttäjän tietokentät (rivi 98) ja asiakkaan omien listojen suodattimet (rivit 27 ja 30) eivät ole käyttöönoton edellytys.
- Pintamateriaalisuodatin tehdään tietokenttänä (rivi 98). Siksi se ei välttämättä ehdi käyttöönottoihin, vaikka se on mukana rivillä 20.
- Lajitieto on jo hakemuksen osalla mainissa (TILA-4702). Tiketti E1 voi alkaa heti. B3 odottaa vain B0:aa.

---

## Avoimet asiat koko epicille

### K1. Onko rivillä 20 jo tikettejä?

Vaatimusmäärittelyn sarakkeessa "Tiketöity Jiraan" on "x" rivillä 20. Epicin TILA-4434 lapsitikettejä ei ole vielä tarkistettu tätä luonnosta vasten.
Vaihtoehdot:
1. Tarkista epicin tiketit ennen kuin tämän luonnoksen tiketit luodaan. Jos tiketti kattaa saman tarpeen, viittaa siihen tai jätä luonnoksen tiketti pois.
2. Luo kaikki tiketit, kuten rivi 9 sanoo, ja siivoa päällekkäisyydet myöhemmin.

Suositus: vaihtoehto 1. Kaksi tikettiä samasta tarpeesta voi johtaa kahteen toteutukseen. Tarkistus vie muutaman minuutin.

---

## Osa B. Asiakkaan tilahaku (kesä 2027 ja talvi 27-28)

Rivin 20 user story muuttui 25.11.2026 versiossa. Se ei enää luettele suodattimia: "Asiakkaana haluan pystyä löytämään tarpeisiini sopivan tilan vaivattomasti, käyttäen tarkoituksenmukaisia hakusuodattimia."
Kommentti (Milla/Jesse) lisättiin: hakusuodattimia käsitellään kokonaisuutena, eli miten Varaamossa etsitään ja löydetään tiloja. Uudet suodattimet voivat sekoittaa hakua lisää, koska nykyiset suodattimet ovat jo hyvin liikuntakeskeisiä.
Kommentti (Eerikki/Lassi) luettelee yhä hinnan, lajisoveltuvuuden, sijainnin, koon ja pintamateriaalin.
Siksi tilahaku selvitetään ensin kokonaisuutena (B0). Tiketit B1–B4 tarkentuvat sen tuloksen mukaan.

### B0. Tilahaun kokonaisuuden selvitys

Labelit: design. Estää: B1, B2, B3, B4.

```
Type: research

Selvitetään, miten asiakas etsii ja löytää tiloja Varaamossa. Uusia suodattimia ei lisätä yksi kerrallaan ennen tätä.

h3. Tausta
* Vaatimus: asiakas löytää tarpeisiinsa sopivan tilan vaivattomasti tarkoituksenmukaisilla hakusuodattimilla.
* Toive: hinta, lajisoveltuvuus, sijainti, koko ja pintamateriaali.
* Riski: lisäsuodattimet voivat sekoittaa hakua. Nykyiset suodattimet ovat jo hyvin liikuntakeskeisiä, mutta Varaamossa on myös muita tiloja.

h3. Selvitettävät asiat
* Mitkä nykyiset suodattimet ovat käytössä ja mitkä eivät?
* Mitkä suodattimet näytetään kaikille ja mitkä vain osalle tiloista, esim. varausyksikön tyypin mukaan?
* Miten uudet suodattimet (B1–B4 ja tietokentät C1–C5) sijoittuvat hakulomakkeeseen?
* Toimiiko sama ratkaisu yksittäis- ja kausivarausten haussa?

h3. Tulos
* Hakulomakkeen luonnos ja päätös suodattimista.
* Tikettien B1–B4 tarkennus.

Vaatimusrivi 20.
```

### B1. Kokosuodatin asiakkaan tilahakuun

Labelit: frontend. Estäjä: B0.

```
Asiakas voi rajata tilahaun tilan koon (m²) mukaan.

h3. Toteutus
* Lisää yksittäis- ja kausivarausten hakulomakkeisiin koko-suodatin (vähintään m²).
* Backendissä on jo {{surface_area_gte}} ja {{surface_area_lte}}.

h3. Huomio
* Tilat, joilta {{surface_area}} puuttuu, putoavat pois tuloksista. Tarkistetaan datan kattavuus ennen julkaisua.

h3. Avoin kysymys: odottaako tämä B0:aa?
Backend on jo valmis, ja kaupungin kommentti listaa koon. Tiketti on pieni.
Vaihtoehdot:
# Odota B0:aa, kuten luonnos sanoo.
# Aloita heti. B0 voi myöhemmin siirtää suodattimen toiseen paikkaan lomakkeella.

Suositus: vaihtoehto 1. B0:n syy on, että suodattimia ei lisätä yksi kerrallaan. Jos koko lisätään ennen B0:aa, sama ongelma alkaa jo. B0 pitää kuitenkin aloittaa ajoissa, jotta kesän 2027 käyttöönotto ehtii.

Vaatimusrivi 20.
```

### B2. Hintasuodatin asiakkaan tilahakuun

Labelit: backend, frontend. Estäjä: B0.

```
Asiakas voi rajata tilahaun hinnan mukaan.

h3. Toteutus
* {{ReservationUnitFilterSet}}: lisää hintasuodatin aktiivisen hinnoittelun mukaan (esim. "vain maksuttomat" ja "enintään X €").
* Suodatin käyttää perushintaa. Hintaryhmiä ei huomioida.
* Jos asiakas on valinnut kestosuodattimen ({{reservable_minimum_duration_minutes}}), hinta lasketaan sille kestolle.
* Lisää suodatin hakulomakkeisiin.

h3. Avoimet kysymykset
* Mihin hintaa verrataan, kun kestoa ei ole valittu?
* Hinnoittelun yksikkö ({{price_unit}}) vaihtelee: 15 min, 30 min, tunti, puoli päivää, päivä, viikko tai kiinteä. Miten kiinteä hinta ja päivähinta verrataan?

Vaihtoehdot, kun kestoa ei ole valittu:
# Tuntihinta. Helppo ymmärtää. Kiinteää hintaa, päivähintaa ja viikkohintaa ei voi muuntaa tuntihinnaksi järkevästi.
# Varauksen vähimmäishinta: hinta lasketaan varausyksikön lyhimmälle varauskestolle ({{min_reservation_duration}}). Kenttä voi olla tyhjä. Silloin hinta lasketaan yhdelle hinnoittelun yksikölle. Toimii kaikilla hinnoittelun yksiköillä, myös kiinteällä hinnalla.

Suositus: vaihtoehto 2. Se kertoo, mitä asiakas maksaa vähintään, eikä se tarvitse muunnossääntöä kiinteälle hinnalle ja päivähinnalle. Lopullinen päätös tehdään B0:ssa.

h3. Huomio
* Jos suodattimen pitää huomioida hintaryhmät, hintakomponentit tai muut hinnoittelun säännöt, tiketti laajenee selvästi.

Vaatimusrivi 20.
```

### B3. Lajisoveltuvuus varausyksikölle ja hakuun

Labelit: backend, frontend. Estäjä: B0.

```
Pääkäyttäjä voi merkitä varausyksikölle sopivat lajit. Asiakas voi hakea tiloja lajin mukaan.

h3. Toteutus
* Lisää {{ReservationUnit}}-malliin many-to-many-relaatio {{Sport}}-malliin.
* Lajit muokattavissa varausyksikön muokkaussivulla.
* {{ReservationUnitFilterSet}}: lisää suodatin {{sports}}.
* Lisää lajisuodatin asiakkaan hakulomakkeisiin.

h3. Huomio
* Suodatin on hyödyllinen vasta, kun lajit on syötetty varausyksiköille. Varaamon henkilöstö syöttää datan.

h3. Avoin kysymys: oma relaatio vai tietokenttä?
Rivi 98 mainitsee lajisoveltuvuuden esimerkkinä tietokentästä (osa C). Tämä tiketti tekee sen omana relaationa.
Vaihtoehdot:
# Oma many-to-many-relaatio {{Sport}}-malliin (tämä tiketti). Sama lajilista kuin hakemuksilla. Myöhemmin käsittelijä voi verrata hakemuksen osan lajia varausyksikön lajeihin, esim. jakotyökalussa. Tarvitsee oman kentän muokkaussivulle ja oman suodattimen.
# Tietokenttä osasta C. Ei omaa koodia. Pääkäyttäjä kirjoittaa lajit uudelleen valintakentän vaihtoehdoiksi. Listat voivat erota toisistaan, eikä hakemuksen lajiin ole yhteyttä.

Suositus: vaihtoehto 1. Lajilista on jo olemassa, ja yhteinen lista pitää tiedot yhtenäisinä. Rivi 98 sanoo myös, että tietokentällä ei saa olla vaikutusta muihin toimintoihin. Yhteys jakotyökaluun rikkoisi tämän säännön, joten se tarvitsee oman relaation.

Vaatimusrivi 20.
```

Pintamateriaali (rivi 20) tehdään pääkäyttäjän tietokenttänä osassa C. Sille ei tehdä omaa kenttää.

### B4. Sijaintihaun selvitys

Labelit: design. Estäjä: B0.

```
Type: research

Selvitetään, miten asiakas hakee tiloja sijainnin mukaan.

h3. Selvitettävät asiat
* Postinumero, kaupunginosa vai etäisyys (gps)?
* Tarvitaanko karttanäkymä?
* Mistä sijaintitieto tulee? Toimipisteen osoite (TPREK) vai oma kenttä?

h3. Tulos
* Päätös ratkaisusta ja toteutustiketit epiciin TILA-4434.

Vaatimusrivi 20.
```

---

## Osa C. Pääkäyttäjän tietokentät ja suodattimet (rivi 98, prio 2)

### C1. Tietokenttien mallin selvitys

Labelit: backend, design. Estää: C2.

```
Type: research

Pääkäyttäjä haluaa lisätä tiloille uusia tietokenttiä ja suodattimia ilman kehitystyötä. Esimerkkejä: leveys, pituus, korkeus, pintamateriaali, tilan tyyppi, lajisoveltuvuus ja varustelu.

h3. Rajaus vaatimusmäärittelystä
* Tietokenttä vaikuttaa vain siihen, mitä asiakkaalle näytetään ja millä hän voi suodattaa.
* Tietokentällä ei saa olla muita vaikutuksia tai riippuvuuksia muihin toimintoihin.

h3. Selvitettävät asiat
* Kenttätyypit: numero (esim. leveys metreinä), valinta listasta (esim. pintamateriaali), kyllä/ei? Tarvitaanko vapaata tekstiä?
* Kuuluuko tieto varausyksikölle ({{ReservationUnit}}) vai tilalle ({{Space}})? Asiakkaan haku palauttaa varausyksiköitä.
* Näytetäänkö kenttä vain tietyille varausyksikön tyypeille ({{ReservationUnitType}})? Vaatimus: näytä tilatyypin mukaan vain olennaiset tiedot.
* Mitkä kentät näkyvät suodattimina asiakkaan haussa? Valitseeko pääkäyttäjä tämän kenttäkohtaisesti?
* Korvaako tämä varusteet ({{Equipment}})?
* Lajisoveltuvuus: luonnos suosittaa omaa relaatiota {{Sport}}-malliin (B3), ei tietokenttää. Katso B3:n avoin kysymys.

h3. Päätetty
* Pintamateriaali tehdään tietokenttänä, ei omana kenttänä. Se on ensimmäinen valintalistatyyppinen kenttä (esim. tekonurmi, parketti, hiekka).
* Käännökset: fi, sv, en.

h3. Tulos
* Päätös tietomallista ja asiakkaan suodatin-UI:n luonnos.
* Toteutustikettien C2–C5 tarkennus.

Vaatimusrivi 98.
```

### C2. Tietokenttien malli ja Django admin

Labelit: backend. Estäjä: C1. Estää: C3, C4.

```
Toteutetaan tietokenttien malli C1:n päätöksen mukaan.

h3. Toteutus (tarkentuu C1:ssä)
* Malli kenttien määrittelylle: nimi (käännökset), tyyppi, valintavaihtoehdot, järjestys, näytetäänkö suodattimena, varausyksikön tyypit.
* Malli kentän arvolle varausyksiköllä.
* Pääkäyttäjä hallinnoi kenttien määrittelyjä Django adminissa.
* GraphQL API: kenttien määrittelyt ja varausyksikön arvot.

h3. Hyväksymiskriteerit
* Pääkäyttäjä voi lisätä, muokata ja poistaa kentän Django adminissa ilman koodimuutosta.
* Kentän poisto ei riko varausyksiköitä, joilla on arvo.

Vaatimusrivi 98.
```

### C3. Tietokenttien muokkaus varausyksikön muokkaussivulla

Labelit: frontend. Estäjä: C2.

```
Käsittelijä tai pääkäyttäjä syöttää tietokenttien arvot varausyksikön muokkaussivulla.

h3. Toteutus
* Lisää muokkaussivulle osio, joka näyttää varausyksikön tyypille määritellyt kentät.
* Syöttökenttä riippuu kentän tyypistä (numero, valinta, kyllä/ei).
* API:n mutaatio arvojen tallennukseen.

Vaatimusrivi 98.
```

### C4. Tietokenttien suodattimet tilahaun API:in

Labelit: backend. Estäjä: C2. Estää: C5.

```
Asiakas voi suodattaa varausyksiköitä tietokenttien arvoilla.

h3. Toteutus
* {{ReservationUnitFilterSet}}: lisää suodatin, joka ottaa kentän tunnisteen ja arvon.
* Numerokentät: vähintään ja enintään. Valintakentät: yksi tai useampi vaihtoehto.
* Vain kentät, jotka on merkitty suodattimiksi, ovat käytössä.

h3. Hyväksymiskriteerit
* Suodattimilla on testit.
* Hakukysely ei hidastu merkittävästi. Tilahaku on kuuma polku.

Vaatimusrivi 98.
```

### C5. Tietokentät asiakkaan tilahakuun ja varausyksikön sivulle

Labelit: frontend. Estäjä: C4.

```
Asiakas näkee tietokentät varausyksikön sivulla ja voi suodattaa niillä haussa.

h3. Toteutus
* Varausyksikön sivu: näytä tietokenttien arvot.
* Yksittäis- ja kausivarausten hakulomakkeet: näytä suodattimena merkityt kentät. Suodattimet muodostuvat API:n määrittelyistä, eivät koodista.
* Valinnat näkyvät suodatintageina ja säilyvät URL-parametreina, kuten muut suodattimet.

Vaatimusrivi 98.
```

---

## Osa E. Asiakkaan omat varaukset ja hakemukset (prio 1, ei käyttöönoton edellytys)

### E1. Viikonpäivä-, kellonaika-, laji-, kohderyhmä- ja lähetysaikasuodattimet API:in

Labelit: backend. Estää: E2, E3.

```
Asiakas tarvitsee lisää suodattimia omiin varauksiin ja hakemuksen osiin.

h3. Toteutus
* {{ReservationFilterSet}}: lisää suodattimet viikonpäivälle (monivalinta), kellonajalle (alku ja loppu), {{sport}} (monivalinta, pk) ja {{age_group}} (monivalinta, pk).
* Varauksen laji tulee kausivarauksen hakemuksen osalta: varaus, toistuva varaus, jaettu vuoro, varausyksikkövalinta, hakemuksen osa.
* Lajisuodatin löytää vain urheilulomakkeen hakukierroksilta jaetut kausivaraukset. Yksittäisvarauksella ei ole lajia, eikä sitä lisätä.
* "Muu laji" näkyy omana valintanaan lajisuodattimessa. Se tarkoittaa: {{sport}} on tyhjä ja {{sport_other}} sisältää tekstiä.
* Kellonaikasuodatin löytää varaukset, jotka ovat osittainkin valitulla aikavälillä. Sama sääntö kuin päivämääräsuodattimessa. Esimerkki: valinta 18-20 löytää varaukset 18-19, 17-19 ja 19-21.
* {{ApplicationSectionFilterSet}}: lisää suodatin hakemuksen lähetysajalle ({{application__sent_at}}, päivämääräväli). Tarvitaan vain, jos E3:n vastaus on vaihtoehto 2 tai 3.

h3. Avoin kysymys: viikonpäivä, kun varaus kestää yli keskiyön
Mökit ja muut usean päivän varaukset alkavat yhtenä päivänä ja päättyvät toisena.
Vaihtoehdot:
# Varaus vastaa viikonpäivää, jos jokin osa varauksesta on sinä päivänä.
# Varaus vastaa vain alkamispäivän viikonpäivää.

Suositus: vaihtoehto 1. Se on sama päällekkäisyyssääntö kuin kellonaikasuodattimessa ja päivämääräsuodattimessa. Asiakas näkee saman logiikan kaikissa aikasuodattimissa.

h3. Huomio: kellonaika, kun varaus kestää yli keskiyön
* Päällekkäisyyssääntö pitää toimia myös varauksille, jotka kestävät yli keskiyön. Esimerkki: varaus 23-01 on osittain välillä 00-02. Varaus, joka kestää 24 tuntia tai yli, vastaa jokaista kellonaikaa.
* Vertailu vain kellonajoilla ({{begins_at}} ja {{ends_at}} Suomen aikana) ei toimi näissä tapauksissa. Testit kattavat ne.

h3. Hyväksymiskriteerit
* Suodattimet toimivat GraphQL API:ssa ja niillä on testit.
* Viikonpäivä ja kellonaika lasketaan Suomen aikavyöhykkeessä.
* Testit kattavat varaukset, jotka kestävät yli keskiyön.

Vaatimusrivit 27 ja 30.
```

### E2. Suodattimet asiakkaan omiin varauksiin

Labelit: frontend. Estäjä: E1.

```
Asiakas voi suodattaa omia varauksiaan.

h3. Toteutus
* Lisää "Omat varaukset" -sivulle suodattimet: päivämääräväli, viikonpäivä, kellonaika, toimipiste, varausyksikkö, laji, hinta, kohderyhmä ja status.
* Lajisuodattimessa on valinta "Muu laji".
* Lajisuodattimella on ohjeteksti: se löytää vain urheilulomakkeen hakukierroksilta jaetut kausivaraukset.

h3. Hyväksymiskriteerit
* Valinta rajaa varauslistan.
* Valinnat säilyvät URL-parametreina.
* Lajisuodattimen ohjeteksti näkyy.

h3. Huomio
* "Tila" tarkoittaa varausyksikköä. Rivin 52 kommentti sanoo: "Varausyksikkö, eli meidän tapauksessa tila".

Vaatimusrivi 30.
```

### E3. Suodattimet asiakkaan omiin hakemuksen osiin

Labelit: frontend. Estäjä: E1.

```
Asiakas voi suodattaa omia hakemuksen osiaan.

h3. Toteutus
* Lisää suodattimet: toimipiste, varausyksikkö, status ja lähetysaika.
* {{ApplicationSectionFilterSet}} suodattaa jo toimipisteen, varausyksikön ja statuksen mukaan.

h3. Avoin kysymys PO:lle: mihin suodattimet tulevat?
Vaatimus puhuu hakemuksista. Kommentin mukaan hakija tekee yleensä yhden hakemuksen per hakukierros, ja yhdessä hakemuksessa voi olla jopa 100 hakemuksen osaa.
Asiakas näkee hakemuksen osat nyt kahdessa paikassa:
* "Omat hakemukset" -sivu listaa hakemukset, ei hakemuksen osia.
* Yhden hakemuksen sivulla on välilehdet "Varaukset" ja "Hakemus". Molemmat listaavat sen hakemuksen osat.

Vaihtoehdot:
# Yhden hakemuksen sivu: suodata sen osia toimipisteen, varausyksikön ja statuksen mukaan. Tässä ovat ne 100 osaa. Aikaleimasuodatin ei ole hyödyllinen, koska kaikilla saman hakemuksen osilla on sama lähetysaika.
# "Omat hakemukset" -sivu: suodata hakemuslistaa kaikilla neljällä kentällä. Vastaa vaatimuksen sanamuotoa. Kun hakemuksia on yksi per kierros, lista on lyhyt ja suodatin tekee vähän.
# Uusi sivu, joka listaa asiakkaan kaikkien hakemusten osat kaikilla neljällä suodattimella. Kattavin, mutta eniten työtä.

Suositus: vaihtoehto 1. Se vastaa kommenttia, jonka mukaan yhdessä hakemuksessa voi olla 100 osaa, ja user storyn tavoitetta nähdä, mitkä vuorot asiakas sai. Aikaleimasuodatin jätetään pois.

Tiketin toteutus ja estäjät tarkentuvat vastauksen mukaan. Vaihtoehto 1 ei tarvitse lähetysaikasuodatinta tiketistä E1.

Vaatimusrivi 27.
```
