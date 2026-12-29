# Where default parameters can come from

28 December 2026. [read] means the source itself was read, [extract] means only a search engine's extract of it.
This is a reading of the terms, not legal advice.

**Set aside the same day:** the owner chose to focus on the software only, so neither source is being pursued.

## Findings

1. **The German vehicle diaries (KiD) look legally usable, including commercially.** One check is left: the wording on
   the download page.
2. **The files have not been opened.** The KBA site asks for a captcha, so a person has to download them.
3. **KiD can describe what a vehicle does in a day, but not how many vehicle-days a business makes.** It sampled
   vehicles, not establishments.
4. **San Diego's coefficients cover that missing part**, and need SANDAG's permission.
5. **REM2030, a German GPS data set, is ruled out.** Its [terms][rem] allow scientific use only, and companies pay
   EUR 1,000 [read].

## KiD terms

| Evidence | What it says |
| --- | --- |
| [KBA data page][kba] [extract] | The 2002 and 2010 public use files are fully anonymous and a free download for anyone |
| [KBA notices][notices] [extract] | Data and statistics KBA publishes are under the Data licence Germany, attribution, version 2.0 |
| [That licence][dlde] [read] | Commercial and non-commercial use, changes and merging allowed; name the provider, licence and data set, and say the data was changed |
| [German data use act, section 4][dng] [read] | Public data may be used for any commercial or non-commercial purpose; licences must be proportionate |

- The act does not cover data with restricted access or third-party intellectual property (section 2(3)) [read].
- The ministry, not KBA, is named as the source of KiD [extract]. That is why the download page needs checking.
- The DOIs shown for the files do not resolve [read]. Cite the KBA page as well.
- The larger 2010 scientific file needs a contract and is for scientific institutions [extract].

## What KiD 2010 holds

From the official [overview report][report] [read].

- 70,249 vehicle-days, 117,377 trips and 44,393 trip chains, with a 44.7% response rate.
- Up to 205 attributes per vehicle and 116 per trip. The public file may hold fewer.
- The sample concentrates on company cars and goods vehicles up to 3.5 t payload, which is our weakest segment. Heavier
  vehicles were sampled much less.
- Vehicles were kept only if every trip of the day was complete.
- Its "trip chains" are not tours, and the report says so. Tours have to be rebuilt from the trips.

The 3.5 t limit is payload, not gross weight, so this group includes trucks heavier than an Australian light commercial
vehicle.

Published weekday averages for goods vehicles up to 3.5 t payload [read]:

| Measure | Value |
| --- | --- |
| Trips per vehicle a day, commercial owners | more than 8, idle vehicles included |
| Business trips ending at a customer's home | 38% |
| Ending at another business | 19% |
| Ending at own premises | 19% |
| Ending at a construction site | 16% |
| Ending at a transfer point | 4% |

About one business trip in five returns to base, so roughly four stops for each return. That is my arithmetic, and an
average over very different vehicles.

## What each source could give us

| Model step | KiD | San Diego |
| --- | --- | --- |
| Vehicle-days per establishment or job | No | Yes |
| Share of vehicles idle on a day | Yes | Not checked |
| Start time | Likely | Yes |
| Number of stops and return to base | Likely | Yes |
| Purpose and type of the next stop | Likely | Yes |
| Trip length to calibrate against | Likely | Yes |
| Choice of the next zone | Unlikely in the public file | Yes, for San Diego's zones and costs |
| Stop duration | Likely | Yes |

"Likely" means the survey collected it, but the public file has not been opened to confirm it.

## If SANDAG says no

Vehicle-days per job would have to come from local fleet and jobs data, scaled to traffic counts. That is close to what
our city models do today, so the gain would be in tours and time of day, not in generation.

## Checks to run on the KiD files

1. Is the licence stated on the download page or in the package?
2. Are single trips kept, with start and end times, distance, purpose and destination type?
3. Is the owner's industry kept, and at what detail?
4. Are urban areas identified, so that rural and long-distance vehicles can be left out?
5. How many commercial vans and trucks are left per industry group?

If trips or industry were removed, KiD would only give averages, and San Diego would become the main source.

[kba]: https://www.kba.de/DE/Statistik/Forschungsdatenzentrum/Datenangebot/Kraftfahrzeugverkehr_in_Deutschland/kraftfahrzeugverkehr_in_deutschland_node.html
[notices]: https://www.kba.de/EN/Service/Hinweise_en/hinweise_en.html
[dlde]: https://www.govdata.de/dl-de/by-2-0
[dng]: https://www.gesetze-im-internet.de/dng/BJNR294200021.html
[rem]: https://www.isi.fraunhofer.de/content/dam/isi/dokumente/cce/2015/rem2030/TermsOfUse_REM2030_Database.pdf
[report]: https://www.kba.de/DE/Statistik/Forschungsdatenzentrum/Datenangebot/Kraftfahrzeugverkehr_in_Deutschland/downloads/download_kid_2010_ueberblicksbericht.pdf?__blob=publicationFile&v=2
