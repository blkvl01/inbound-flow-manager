# Inbound Flow Manager – v0.1.24

Biztonsági karbantartás, a működés nem változik.

- Frissült a beépített webszerver-csomag, amelynek az előző változatában
  ismert sérülékenység volt.
- A program rögzített, ellenőrzött csomaglistából készül, felesleges
  csomagok nélkül. Teendő nincs.

## Előző kiadás: v0.1.23

Biztonsági javítás, a működés nem változik.

- A program csak aláírt frissítést telepít. Ha az aláírás hiányzik vagy
  hibás, a jelenlegi verzió indul tovább. Teendő nincs.

## Előző kiadás: v0.1.22

Biztonsági javítás, a működés nem változik.

- A program csak a saját felületéről fogad módosítást. Egy másik weboldal
  nem tudja a háttérben átírni a ULD-stackeket vagy a beállításokat.
- A frissítések ezentúl a külön kiadási tárolóból érkeznek. Teendő nincs,
  a program magától átáll.

## Előző kiadás: v0.1.21

Közös HGL-színek és pontosabb pihenőidő.

- A felület a többi operációs programmal közös HGL-színeket kapta: indigó
  fő szín, zöld kész, piros csak hiba, borostyán figyelmeztetés. A sötét
  téma világossága és az adatszínek nem változtak.
- A B2B-prioritás piros árnyalata a közös hibaszínhez igazodik.
- Pihenő: az érkezéshez kötött „14.30-ig” típusú vég az érkezés napján
  marad, másnap reggel nem válik újra aktívvá.

## Előző kiadás: v0.1.20

Döntött audit-tételek: egységes kiadható-számláló, Betárolva-takarítás, magyar KPI.

- A kártya „X/Y kiadható” számlálója ugyanabból az E_COMM N oszlopból
  számol, mint a „Rakodás tételei” zöld sorai, így a kettő nem tér el.
- A Betárolva-jelölés 30 nap után törlődik, ha az AWB már nincs az élő
  adatban. A közös fájlt a program csak változáskor olvassa újra.
- Régi E_COMM mentésnél „E_COMM utolsó mentés: N perce” felirat jelenik meg
  „nem olvasható” helyett. A küszöb a config.json-ban állítható (alap 60 perc).
- A KPI oldal feliratai magyarul.

## Előző kiadás: v0.1.19

Audit-javítások: biztonságosabb közös állapot, pontosabb adatolvasás.

- Ha a közös Betárolva-, megjegyzés- vagy felülbírálás-fájl nem olvasható,
  a program nem írja felül, hanem hibaüzenetet ad.
- A Betárolva gomb a kívánt állapotot állítja be, nem vált oda-vissza. A
  háttérfrissítés nem írja felül a friss betárolást.
- Pihenő-szöveg helyesen: „14.30-ig”, „9h-ig”, dátum és idő, „8 óra”.
- Az 1899/1900-as álldátumok kiszűrve, a szövegként tárolt súly számként
  olvasva.
- Éjszakai műszakban a Betárolt nézetből éjfélkor nem esnek ki a tételek.
- KPI trend: nincs „None” sorozat.
- TV: a készültségi sáv simábban animál.

## Előző kiadás: v0.1.18

A nyitó oldal javításai: villogásmentes kártyák, AWB-másolás, gyorsabb felület.

- Kártya lenyitása és visszacsukása nem villog többé. A sor kártyái együtt
  nyílnak akkor is, ha az egér a kártyán van; a mozgás alatt a többi kártya
  nem villan fel. Dupla kattintás és szövegkijelölés nem csukja vissza a
  kártyát, a megjegyzés mezőjébe kattintás sem.
- Gyorsabb, egyenletesebb lenyitás forgó nyíllal; a „Rakodás tételei” és a
  „Megjegyzés” is finoman nyílik.
- Egységes kártya-fejléc: fent a sorszám és a jelvények, alatta a prioritás
  oka. A sor kártyái egy magasságban kezdődnek, 1366 px-en sem törik szét.
- Ékezetes prioritás-feliratok, „Felvéve 11.27 08:27 · 1 óra 10 perce”
  (dupla „Felvéve” nélkül), tisztább „Aktív tétel” jelölés.
- Összegzés: új „AWB-k másolása (N)” gomb, az összes aktív (nem betárolt) AWB
  prioritási sorrendben, soronként. A régi gomb neve „Tábla másolása”. Az
  ablak szélesebb, az AWB és az időpont nem törik.
- Gyorsabb felület: üresjáratban 5 másodpercenként 8 helyett 0 szerver-
  callback (csak tényleges változáskor frissít), szűrőváltáskor 13 helyett 1.

## Előző kiadás: v0.1.17

Stabilitási, teljesítmény- és felületi javítások.

- ULD: a V oszlopba írt tengeri konténerszámok (pl. CMAU1234567) nem jelennek
  meg ULD-ként. A rövid töredékek kiesnek, az elírt, de ULD-alakú kódok
  maradnak.
- Gyorsabb, akadásmentesebb felület: a dekoratív háttéranimációk állók, kevesebb
  elmosott réteg, ritkább újrarajzolás. Tétlen képkockaidő a KPI Riporton
  71,6 ms-ról kb. 17 ms-ra, a TV-n 35,4 ms-ról kb. 17 ms-ra csökkent.
- Az Outbound nézet és a nyomtatási előnézet kikerült. A TV és a KPI outbound
  adatai megmaradtak.
- Ablakok billentyűzettel: Tab az ablakon belül marad, Escape bezár. A
  megjegyzés törlése két kattintásos, a ULD-áthelyezés visszavonható.
- TV: lassabb karusszel, lapszámos lapozás, olvashatóbb mértékegységek és
  feliratok, figyelmeztetés, ha az adat elavult.
- Ikonok karakterek helyett, egységes időformátum (pl. 5h 36m), javított
  kontraszt.

## Előző kiadás: v0.1.16

A Program HUB állapotjelentése indításkor és ezután 30 percenként frissül.
A korábbi megosztott munkatérből a migráció csak a közös üzleti állapot
`*.shared.json` fájljait veszi át; a gép helyi tevékenységnaplóját nem másolja
vissza a OneDrive-mappába. Az állapotjelentés hiánya esetén a HUB régebbi
állapotot mutathat a következő frissítésig.

A közös állapot célja ismét közvetlenül a már létező
`Ecommerce - Dokumentumok\Program HUB\Flow Manager` mappa. A program nem hoz
létre `_shared_state` almappát. Ha a céges SharePoint-könyvtár nem regisztrált
OneDrive-gyökérként jelenik meg, a felhasználói profil közvetlen almappáiban is
felismeri például a `HGL Group Hungary Kft\Ecommerce - Dokumentumok` elrendezést.

## Előző javító kiadás: v0.1.15

Az indításkori frissítéskeresés a legújabb publikus kiadás közvetlen
`manifest.json` letöltési címét használja. Így a közös GitHub API-címen
jelentkező névtelen óránkénti kéréskorlát nem akadályozza a verzióellenőrzést.
Az EXE továbbra is csak a manifestben megadott méret és SHA-256 ellenőrzése
után cserélhető.

## Előző javító kiadás: v0.1.14

A Windows önfrissítő külön helyi segédmásolatból végzi az EXE cseréjét, így a
segédfolyamat nem tartja zárolva a cserélendő programfájlt. A segéd a letöltött
fájlt csere előtt újra ellenőrzi, sikertelen csere esetén visszaindítja a korábbi
verziót, és helyi frissítési naplót ír. Sikeres csere után az új verzió indul,
majd eltávolítja a segédmásolatot.

A v0.1.11 és korábbi telepített EXE-k önfrissítőjében még a zárolási hiba van;
ezeknél egyszeri kézi vagy Program HUB-os csere szükséges. A v0.1.13-as Git tag
forrásmentésként létezik, de önálló publikus EXE-kiadás nem készült belőle.

## Korábbi fejlesztések: v0.1.12–v0.1.13

A Program HUB számára a program verziót, futási állapotot és szűkített technikai
eseményeket jelent a meglévő közös munkatérbe. Üzleti rekord és részletes
hibaüzenet nem kerül a jelentésbe.

Az E_COMM olvasó a felismert fejléc alapján továbbra is csak a szükséges 21
mezőt veszi át, de a széles XLSB munkalap felesleges cellaobjektumait már nem
hozza létre. A napi KPI idősávok óránkénti értékeit egyszer összesíti, majd
újrahasználja. Hideg induláskor a bővített ULD-olvasás a teljes betöltés után
indul, így a két XLSB-bejárás nem versenyez egymással az első képernyő előtt.

A közepes szélességű ablakok operatív és KPI fejlécében a frissességi jelzések,
vezérlők és mutatók külön sorba rendeződnek. A kártyák súgószövege biztonságosan jeleníti
meg a forrásból származó értékeket, és a csökkentett mozgás beállításnál a
diagram nem vár késleltetett áttűnésre.

Helyi, azonos forrás-pillanatképen végzett mérés: 11 646 sor / 21 E_COMM mező,
nyers beolvasás 13,87 → 10,85 mp; a teljes összeállítás két-két futásának
átlaga 28,81 → 23,03 mp. Ezek a helyi gép eredményei, más gépen és szinkronállapotban
eltérhetnek. A nyers adattáblák teljesen egyeztek.

## Előző kiadás: v0.1.11

A hideg indulás kezelése javítva lett: a korábbi dashboard-cache többé nem
rejti el túl korán a loading screent. A képernyő addig marad látható, amíg a
friss Excel-adatok és az első ULD-beolvasás is be nem fejeződik.

Az automatikus GitHub-frissítés stabilabb lett lassú vagy időszakosan akadozó
kapcsolat esetén. A letöltési időkorlát 30 percre nőtt, hálózati hiba esetén a
program legfeljebb háromszor újrapróbálja a letöltést, és a legalább kétórás
félbehagyott ideiglenes frissítési fájlokat induláskor kitakarítja.

Az E_COMM beolvasás legfeljebb a 25 000. Excel-sorig dolgozik. Az ULD-lista
gyors útvonala először a helyi OneDrive-fájlt olvassa, és csak szükség esetén
készít biztonságos munkamásolatot, ezért induláskor nem készül felesleges
második teljes XLSB-másolat.

A betöltési képernyő a teljes adatbetöltés végéig látható marad, és a százalékos
progress bar mellett az aktuális műveletet és a feldolgozott sorokat is mutatja.

Az automatikus leállítás POST- és böngésző-inaktivitási határa 2 órára nőtt.

A kiadás egyetlen futtatható fájlja a `FlowManager.exe`. A program a közös
Excel/OneDrive munkateret nem módosítja és nem igényel `_internal` mappát.

A loading képernyő nem tartalmaz tesztnézet-indítót. A közös állapotmappa
automatikusan a felhasználó meglévő OneDrive-mappájában, az
`Ecommerce - Dokumentumok\Program HUB\Flow Manager\_shared_state` vagy
`Ecommerce - Documents\Program HUB\Flow Manager\_shared_state` útvonalon kereshető.
Ha a `Program HUB\Flow Manager` már létezik, a hiányzó `_shared_state` almappát
a program automatikusan létrehozza. Indításkor rövid ideig újrapróbálja a
OneDrive-feloldást, ezért a felhasználónak normál esetben nem kell mappát
választania. A dashboard cache és az aktivitásnapló helyi felhasználói mappába
kerül; a OneDrive-on csak a közös műveleti állapot marad.

Kiadási assetek:

- `FlowManager.exe`
- `manifest.json`
- `FlowManager.exe.sig`

A dokumentáció tájékoztató jellegű; a frissítő működéséhez az EXE, a
manifest és az aláírás szükséges.
