# KeyTray-manual

KeyTray er et gratis Windows-program til musen **Keychron G6 HE**, med eller uden TurboLink 8K-docken. Det ligger i proceslinjen ved uret og viser batteriet, skifter profil og polling-rate og holder styr på dine batterier, spil og dit forbrug.

KeyTray er lavet af mrestore og er **ikke tilknyttet Keychron**. Det sender kun de kommandoer, som Keychrons egen Launcher selv bruger.

[English version](MANUAL.md)

## Indhold

1. [Installation og første start](#installation-og-første-start)
2. [Ikonet og menuen i proceslinjen](#ikonet-og-menuen-i-proceslinjen)
3. [KeyTray-vinduet](#keytray-vinduet)
4. [Profiler og spilregler](#profiler-og-spilregler)
5. [Polling-rate](#polling-rate)
6. [Batteri](#batteri)
7. [TurboLink 8K-docken og lys](#turbolink-8k-docken-og-lys)
8. [Test-siden](#test-siden)
9. [Statistik og KeyTray Wrapped](#statistik-og-keytray-wrapped)
10. [Beskeder, milepæle og ugeopsummering](#beskeder-milepæle-og-ugeopsummering)
11. [Temaer og egen baggrund](#temaer-og-egen-baggrund)
12. [Genvejstaster og kommandolinje](#genvejstaster-og-kommandolinje)
13. [Dine data, backup og privatliv](#dine-data-backup-og-privatliv)
14. [Fejlfinding](#fejlfinding)
15. [Afinstallation](#afinstallation)

## Installation og første start

1. Hent **KeyTray-Setup.exe** fra den nyeste release på [GitHub](https://github.com/mrestore-dk/keytray/releases/latest).
2. Kør filen. KeyTray installeres kun for din bruger og kræver ikke administratorrettigheder. Du kan vælge, at KeyTray skal starte med Windows, og få en genvej på skrivebordet.
3. KeyTray starter, og en **velkomstguide** hjælper dig med at finde musen, vælge sprog og tema og tilføje dit første spil. Du kan vise den igen under **Om → Vis velkomstguiden igen**.

**Windows SmartScreen** kan advare første gang, fordi KeyTray ikke er kodesigneret. Klik **Flere oplysninger → Kør alligevel**. Vil du tjekke, at du har den ægte fil, kan du sammenligne filens SHA256-checksum med den i `SHA256SUMS.txt` på release-siden. I PowerShell:

```powershell
Get-FileHash .\KeyTray-Setup.exe
```

KeyTray starter i proceslinjen ved uret. Kan du ikke se ikonet, så klik på den lille pil på proceslinjen og træk KeyTray-ikonet ud på proceslinjen.

**Bærbar udgave:** Vil du ikke installere noget, kan du i stedet hente **KeyTray.exe** og lægge den i en mappe, du beholder, fx `Dokumenter\KeyTray`. **Start med Windows** peger på filen, så kør den ikke fra en mappe, du rydder op i.

**Opdateringer:** Når der er en ny version, viser KeyTray et banner i vinduet og et punkt i menuen. I den installerede udgave henter **Opdatér nu** det nye installationsprogram, tjekker det mod checksummen fra releasen og installerer det i baggrunden. KeyTray genstarter af sig selv. Den bærbare udgave åbner i stedet release-siden.

## Ikonet og menuen i proceslinjen

Ikonet viser batteriet som trin eller som procenttal (**Indstillinger → Generelt → Ikon**). Hold musen over ikonet for at se batteri, tid tilbage, profil og forbindelse.

- **Venstreklik** åbner KeyTray-vinduet.
- **Højreklik** åbner menuen.

Menuen indeholder:

- **Åbn KeyTray** (Ctrl+Alt+K)
- Batteri og **Aktiv profil**
- **TurboLink 8K**: musens status, firmware, reservebatteri, **Jeg har lige skiftet batteri** og **Batteri i brug**
- **Skift profil** og **Næste profil** (Ctrl+Alt+0)
- **Automatisk profil til spil** og **Spilregler**
- **Polling-rate** med regler pr. program, **Uden for spil** og batterisparer
- **Musinfo** med **Kopiér info**, som er nyttig, hvis du skal rapportere en fejl
- **Andre Keychron-enheder** (Bluetooth)
- **Batterirapport med grafer** og **KeyTray Wrapped**
- **Indstillinger**, **Diagnostik**, **Åbn Keychron Launcher**, **Om** og **Afslut**

## KeyTray-vinduet

Tryk **Ctrl+Alt+K** eller venstreklik på ikonet. Vinduet åbner i sit eget programvindue (WebView2, som er indbygget i Windows 10 og 11). Mangler WebView2, åbner det i Microsoft Edge i stedet. Du kan selv vælge Edge under **Indstillinger → Ekstra → Eget programvindue**.

![Oversigt](manual/da/overview.png)

**Oversigt** viser:

- Batteriet med tid tilbage, DPI og polling-rate
- **Profil** og **Polling-rate**: klik for at skifte
- **Forbrug i dag**: en graf over distancen de sidste 7 dage, dagens distance og klik og næste milepæl
- **Batterier**: dine to udskiftelige batterier, se [Batteri](#batteri)
- **Spilsessioner** og **Pr. spil**: en graf over spilletiden de sidste 14 dage og tid, distance og batteriforbrug pr. spil. KeyTray viser spillets eget ikon, som læses fra spillets programfil, første gang det kører

![Oversigt, nederste del](manual/da/overview-2.png)

Menuen til venstre starter med dine **enheder**: musen og, når du bruger den, TurboLink 8K-docken. Under musens navn ser du små statusfelter for batteri, forbindelse og om musen er aktiv eller sover. De andre sider er **Spilregler**, **Indstillinger**, **Test**, **Statistik** og **Om**. Ændringer gemmes med det samme.

## Profiler og spilregler

![Spilregler](manual/da/rules.png)

**Profilnavne og farver:** Under **Spilregler** kan du give hver profil et navn, fx "Desktop" og "BF6", og en farve. Navnene bruges i menuen, på skærmvisningen og i statistikken. Klik på en farve igen for at fjerne den.

**Automatisk profil til spil:** Når et spil, du har en regel for, er aktivt, skifter KeyTray til spillets profil og tilbage til **Standardprofil**, når spillet ikke længere er aktivt. Vælg, hvornår der skal skiftes:

- **er i forgrunden:** skifter tilbage, når du Alt+Tabber ud af spillet
- **kører:** beholder spilprofilen, til spillet lukkes

**Tilføj et spil:** Skriv programnavnet, fx `bf6.exe`, vælg en profil og klik **Tilføj**. Programnavnet finder du i Jobliste → **Detaljer**. Du kan også bruge menuen: **Spilregler → Tilknyt aktivt program til profil …** og så skifte til spillet inden for 5 sekunder.

> KeyTray skifter mellem de profiler, der er gemt på musen. Hvad en profil indeholder (DPI, knapper, lift-off osv.), ændrer du i Keychron Launcher.

## Polling-rate

Styring af polling-raten er **slået fra som standard**. Slå den til under **Indstillinger → Polling-rate → Lad KeyTray styre polling-raten**.

- **Polling-rate pr. spil:** fx 8.000 Hz i ét spil og 4.000 Hz i et andet.
- **Uden for spil:** polling-raten, når intet spil er aktivt. **Ingen ændring** lader den være.
- **Batterisparer:** sænker polling-raten, når batteriet er under et bestemt niveau.

KeyTray vælger kun mellem de polling-trin, der **allerede er gemt på musen**. Mangler du en rate, så tilføj den først i Keychron Launcher.

## Batteri

**Beskeder:** KeyTray advarer, når batteriet bliver lavt (**Indstillinger → Batteri → Advarsel ved lavt batteri**), og kan give besked, når det er fuldt opladet. Windows skjuler almindelige beskeder i fuldskærmsspil, så **Batteriadvarsel på skærmen i spil** viser en advarsel oven på spillet ved 10 % og 5 %.

**Ctrl+Alt+B** viser når som helst batteriet og tiden tilbage oven på spillet.

**Advarsel før du spiller:** Når du har spillet det samme spil mindst 3 gange på 30 dage, ved KeyTray, hvornår og hvor længe du plejer at spille. Op til en time før advarer den, hvis batteriet ikke holder, højst én gang om dagen.

**Batteri A og B:** G6 HE har to udskiftelige batterier. KeyTray opdager, når du skifter, og holder styr på, hvilket der er i brug.

- Giv hvert batteri et navn og en farve under **Indstillinger → Batteri**, fx "Pink" og "Lilla".
- Batterikortene viser timer pr. opladning, antal opladninger og en lille graf over, hvor længe hver opladning holder. "14 % kortere end i starten" betyder, at batteriet er ved at blive slidt.
- Gætter KeyTray forkert, så vælg det rigtige i menuen under **TurboLink 8K → Batteri i brug**, eller klik **Brug dette batteri** på kortet.

**Påmindelse om reservebatteri:** Docken fortæller ikke, hvor opladet reservebatteriet er. Derfor holder KeyTray styr på, hvornår du sidst skiftede, og giver besked, når reservebatteriet bør være fuldt. Opladningstiden indstiller du under **Indstillinger → Batteri**. Har du skiftet, uden at KeyTray opdagede det, så klik **Jeg har lige skiftet batteri**.

## TurboLink 8K-docken og lys

Klik på **TurboLink 8K** under enheder i menuen. Siden viser, om musen er vågen eller sover, og firmwaren på musen og docken. Firmware opdaterer du i Keychron Launcher.

**Lys (eksperimentel)** er slået fra som standard. Slå det til under **Indstillinger → Lys**. KeyTray styrer så lysstyrken på dockens lys, eller musens lys uden dock:

- **Sluk lys** og **Tænd lys**
- **Ladeindikator på docken** til eller fra
- **Nattilstand:** slukker lyset mellem to klokkeslæt

KeyTray ændrer kun lysstyrken, aldrig farven eller effekten.

## Test-siden

![Test-siden](manual/da/test.png)

- **Polling-test:** Bevæg musen hurtigt i cirkler i feltet. Tallet viser, hvor mange bevægelser pr. sekund der når frem til Windows. Ved 4.000 og 8.000 Hz kan pc'ens belastning give lidt lavere tal end indstillingen.
- **Klik-test:** hvor mange gange du kan klikke på 5 sekunder.
- **Reaktionstid:** Klik, så snart feltet bliver grønt. Klikker du for tidligt, starter du forfra. Gennemsnittet af dine sidste 5 forsøg og dit bedste resultat vises.
- **Sensitivitet:** Skriv din sensitivitet i spillet. KeyTray udfylder din nuværende DPI og regner den sensitivitet ud, der giver samme sigtefølelse ved en anden DPI, samt din eDPI. Det forudsætter, at spillets sensitivitet virker som en gange-faktor, som i de fleste skydespil.

## Statistik og KeyTray Wrapped

**Statistik** viser batterirapporten: batteriniveau over tid, opladning, profiler, forbrug pr. time, batteriskift samt distance og klik pr. dag. Du kan også åbne den fra menuen under **Batterirapport med grafer**.

![KeyTray Wrapped](manual/da/wrapped.png)

**KeyTray Wrapped** laver dine tal om til et billede, du kan dele: distance, klik, spilletid, sessioner, længste session, batteriskift, mest spillede spil og dine bedste testresultater. Vælg **Denne måned**, **I år** eller **Altid**, og klik **Gem i Dokumenter**. Menupunktet **KeyTray Wrapped** gemmer månedens billede med det samme.

## Beskeder, milepæle og ugeopsummering

Under **Indstillinger → Beskeder**:

- **Besked ved profilskift** og **Besked når batteriet er fuldt**
- **Vis skift på skærmen (OSD):** en lille visning, når profil, DPI eller polling-rate skifter, også med hvilket DPI-trin du er på
- **Spilletilstand:** ingen almindelige beskeder, mens et spil er aktivt. Advarsler om lavt batteri kommer stadig igennem.

Under **Indstillinger → Ekstra**:

- **Opsummering efter spil:** tid, batteri, distance og klik, når spillet lukkes
- **Milepæle:** besked, når musen fx har kørt et maraton (42,2 km) eller nået 1 mio. klik. Første gang markerer KeyTray stille det, du allerede har nået.
- **Ugeopsummering:** søndag kl. 20. **Vis ugens opsummering nu** viser den med det samme.
- **Mini-widget:** en lille batteripille, der altid er synlig. Træk den hvorhen du vil, og dobbeltklik for at åbne KeyTray. Den kan skjules i fuldskærmsspil.

## Temaer og egen baggrund

Vælg tema under **Indstillinger → Generelt → Tema**: KeyTrays egne **Automatisk** (følger Windows), **Lyst**, **Mørkt** og **Carbon** (inspireret af Keychron Launcher) eller et af 27 temaer fra ThreatLab Hub. Temaknappen nederst i venstre side skifter mellem Automatisk, Lyst og Mørkt.

**Windows 11-glas:** På Windows 11 bruger de mørke temaer den halvgennemsigtige Mica-baggrund bag vinduet, ligesom Windows' egne programmer. Slå det fra under **Indstillinger → Ekstra → Windows 11-glas**. Det gælder næste gang vinduet åbnes og ikke sammen med en egen baggrund.

**Egen baggrund:** Klik **Vælg billede …** (PNG, JPG, WebP, GIF eller BMP, højst 15 MB). Juster **Mørklægning** og **Sløring**, til teksten er let at læse. KeyTray gemmer en nedskaleret kopi uden metadata som fx GPS-position og sender den aldrig nogen steder hen. **Fjern** går tilbage til temaets baggrund.

## Genvejstaster og kommandolinje

Genvejstasterne er slået til som standard (**Indstillinger → Generelt → Genvejstaster**):

| Genvej | Handling |
|---|---|
| Ctrl+Alt+1 … 5 | Skift til profil 1–5 |
| Ctrl+Alt+0 | Næste profil |
| Ctrl+Alt+B | Vis batteriet på skærmen |
| Ctrl+Alt+K | Åbn KeyTray |

Bruger et andet program allerede en genvej, skriver KeyTray det i loggen og springer den over.

**Kommandolinje** til Stream Deck, AutoHotkey eller genveje. KeyTray skal køre:

| Kommando | Handling |
|---|---|
| `KeyTray.exe --profile 2` | Skift til profil 2 |
| `KeyTray.exe --next-profile` | Næste profil |
| `KeyTray.exe --polling 4000` | Sæt polling-raten (kun trin, der er gemt på musen) |
| `KeyTray.exe --battery` | Vis batteriet på skærmen |
| `KeyTray.exe --open` | Åbn KeyTray-vinduet |
| `KeyTray.exe --wrapped` | Gem månedens KeyTray Wrapped i Dokumenter |

Hver kommando tager et sekund eller to, fordi exe-filen først pakker sig selv ud. Exit-kode: 0 = udført, 1 = fejl, 2 = KeyTray kører ikke.

## Dine data, backup og privatliv

Alt gemmes på din egen PC i `%APPDATA%\KeyTray`:

| Fil | Indhold |
|---|---|
| `settings.json` | Dine indstillinger og spilregler |
| `state.json` | Profil, batterier, milepæle og testresultater |
| `battery_log.csv` | Batteriniveau over tid |
| `sessions.json` | Spilsessioner |
| `usage.json` | Distance og klik pr. dag |
| `background.jpg` | Din egen baggrund, hvis du har valgt en |
| `keytray.log` | Loggen, til fejlfinding |

KeyTray sender **ingen data om dig** nogen steder hen. Den eneste netværksforespørgsel er det valgfrie daglige opdateringstjek mod GitHub (**Indstillinger → Ekstra → Tjek for opdateringer**). Klik-tælleren tæller kun klik og bevægelse fra Keychron-enheder og aldrig, hvad du klikker på eller skriver. Læs mere i [PRIVACY.md](../PRIVACY.md).

**Backup:** **Om → Eksportér** (eller **Indstillinger → Eksportér indstillinger…** i menuen) gemmer dine indstillinger og spilregler i Dokumenter. **Importér** henter dem tilbage, fx på en ny PC.

Bliver en fil ødelagt, fx efter strømsvigt, lægger KeyTray den til side som `*.bad` og starter med standardværdier for den fil.

## Fejlfinding

**"Musen er ikke forbundet" eller ingen mus fundet**
- Tjek, at TurboLink-docken eller modtageren sidder i, og bevæg musen for at vække den.
- Prøv en anden USB-port, helst direkte på PC'en.
- Har du Keychron Launcher åben i browseren samtidig, så luk fanen og prøv igen.
- **Diagnostik → Vis Keychron-enheder** viser, hvad KeyTray kan se.

**Polling-raten skifter ikke**
- Slå **Lad KeyTray styre polling-raten** til.
- KeyTray kan kun vælge trin, der er gemt på musen. Tilføj raten i Keychron Launcher.

**Spilprofilen skifter ikke**
- Tjek programnavnet i Jobliste → **Detaljer**. Det skal passe præcist, fx `bf6.exe`.
- Med **er i forgrunden** skal spillet være det aktive vindue.

**Skærmvisningen (OSD) eller batteriadvarslen vises ikke i spil**
- Sæt spillet til **kantløs** eller **vinduesfuldskærm** (borderless). I eksklusiv fuldskærm lader Windows ikke andre programmer tegne oven på spillet.
- Tjek, at **Vis skift på skærmen (OSD)** er slået til under **Indstillinger → Beskeder**.

**Vinduet åbner ikke eller åbner i Edge**
- Slå **Eget programvindue** fra og til igen under **Indstillinger → Ekstra**. Mangler WebView2, bruger KeyTray Edge.

**Windows Defender eller et andet antivirusprogram advarer**
- KeyTray er ikke kodesigneret og er pakket med PyInstaller, som nogle antivirusprogrammer fejlagtigt markerer. Tjek VirusTotal-linket i release-teksten. Markerer Microsoft Defender filen, så opret gerne et issue på GitHub.

**Rapportér en fejl:** Opret et issue på [GitHub](https://github.com/mrestore-dk/keytray/issues) med:
- teksten fra **Musinfo → Kopiér info**
- hvad du gjorde, og hvad der skete
- `keytray.log` fra **Diagnostik → Åbn log**, hvis det er muligt

## Afinstallation

**Installeret udgave:** Åbn **Indstillinger → Apps → Installerede apps** i Windows, find **KeyTray** og klik **Fjern**.

**Bærbar udgave:**
1. Slå **Start med Windows** fra.
2. Afslut KeyTray fra menuen.
3. Slet `KeyTray.exe`.

Dine indstillinger og din statistik bliver i begge tilfælde liggende i `%APPDATA%\KeyTray`, så de er der, hvis du installerer KeyTray igen. Slet mappen, hvis du vil have dem væk.
