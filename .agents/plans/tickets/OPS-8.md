# OPS-8 · OPS: Vahvistamattomien hakemusten peruutus käsin määräajan jälkeen

Määräajan jälkeen perutaan vahvistamattomien hakemusten maksulliset varaukset ja verkkokaupan tilaukset, ja kerrotaan asiakkaille.
Sen jälkeen vuorot voi varata yksittäisvarauksina.

### Taustaa

* Maauimalakierroksella on vain kymmeniä asiakkaita, joten käsin tehty askel riittää. BE-7 automatisoi tämän julkaisussa 3.
* Käsittelijä voi hylätä reservation seriesin staff UI:ssa (`deny_reservation_series`,
  [reservation_series/mutations.py:60](../../../backend/tilavarauspalvelu/api/graphql/types/reservation_series/mutations.py#L60)).
* Staff UI:ssa ei voi perua verkkokaupan tilausta. Clientissa on `cancel_order`
  ([verkkokauppa_api_client.py:128](../../../backend/tilavarauspalvelu/integrations/verkkokauppa/verkkokauppa_api_client.py#L128)).
* Verkkokauppa estää kassan itse, kun `lastValidPurchaseDateTime` menee ohi. Se ei kuitenkaan poista keskeneräistä tilausta.
* FE-3 näyttää vahvistamattomat hakemukset.

### Toteutus

* Käsittelijä hakee FE-3:n suodattimella vahvistamattomat hakemukset määräajan jälkeen.
* Käsittelijä hylkää niiden maksulliset reservation seriesit staff UI:ssa.
* Skripti perii verkkokaupan tilaukset ja merkitsee `ApplicationSubscription`it perutuiksi.
  Skripti ajetaan komennolla `just infra oc-run-script`. Siinä on tarkistus-, kuiva-ajo- ja ajotila. Skripti katselmoidaan ennen ajoa.
* Asiakkaille kerrotaan peruutuksesta.

### Valmis, kun

* Yhdelläkään vahvistamattomalla hakemuksella ei ole voimassa olevia maksullisia varauksia.
* Niiden verkkokaupan tilaukset on peruttu, ja `ApplicationSubscription`it on merkitty perutuiksi.
* Asiakkaille on kerrottu.

### Avoimet kysymykset

* Lähettääkö seriesin hylkäys asiakkaalle sähköpostin, ja sopiiko sen teksti tähän? Jos ei, kuka kertoo asiakkaille ja miten?
* Peruutetaanko varaukset vai hylätäänkö ne? Hylätty varaus ei näy asiakkaalle peruttuna.

### Riippuvuudet

* Odottaa: [FE-3](FE-3.md)
* Estää: -
