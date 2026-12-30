# Open data for synthesising a city's businesses: US, Australia, Brazil, elsewhere

Researched 2026-12-29. **[read]** = the official (or named) page, file listing or PDF was opened and says so (web pages
through a summarising fetch tool). **[snippet]** = search result only. **[judgement]** = mine. **[memory]** = not checked.
No dataset was downloaded.

## Findings

1. **No country publishes an open list of establishments with activity, jobs and address.** Synthesis has to join
   counts (industry x size x area), jobs by small zone, and point sources.
2. **Brazil is nearest:** RAIS has establishments with activity, size, jobs and postcode, but no name or street.
3. **US:** good county counts and block jobs, but CBP/ZBP drop cells under 3 establishments, and a 2026 Commerce order
   ends noise infusion, so post-2023 CBP will differ and was not yet out.
4. **Australia is weakest for large firms:** the SA2 business counts attach a multi-site firm to one place, and large
   ("profiled") units are not coded to SA2 at all [snippet][abs-meth].
5. **Own-account workers** need separate sources: US Nonemployer Statistics (county), ABS non-employing counts, CNPJ MEI
   flag. LODES, CBP and CEMPRE (for MEIs) leave them out.

## United States

| Source | Geography; industry; size | Unit; own-account | Suppression, noise | Latest; size; access | How |
|---|---|---|---|---|---|
| County Business Patterns (CBP) [cbp-m] | US to county, MSA; NAICS 2-6; <5, 5-9, 10-19, 20-49, 50-99, 100-249, 250-499, 500-999, 1000+ (county splits 1000+ in four) | Establishments with employees. No nonemployers, most government, farm production, rail, post, private households | Employment and payroll noised (flags G <2%, H 2-5%, J 5%+). Since 2017 cells with <3 establishments dropped | 2023; county zip 12 MB; bulk files open | [read][cbp-m] [read][cbp-l] [read][cbp-d] |
| ZIP Business Patterns (ZBP), inside CBP | USPS ZIP; 6-digit detail with the nine size classes | as CBP | as CBP; detail rows cannot be summed to totals [judgement] | 2023; detail 15 MB, totals 785 KB | [read][zbp-l] [read][cbp-d]; ZIP is not ZCTA [snippet][zip] |
| Nonemployer Statistics | County; ~450 NAICS; receipts, no employment | Businesses without employees | Receipts noised; cells need 3+ businesses; new method from 2025 | 2023; county file 22 MB | [read][nes-m] [read][nes-d] |
| QCEW (BLS) | County x NAICS 6 counts and jobs. Size classes only nation (6-digit) and state (sector), Q1 | Establishments, UI-covered jobs | Disclosure suppression | Quarterly into 2026; CSV; public domain | [snippet][qcew-s] [read][qcew-d] |
| LODES 8 WAC (LEHD) | Census block; 20 NAICS sectors. **Jobs, not establishments** | UI-covered and federal jobs; no self-employed or postal workers | Noised workplace counts, small cells synthesised | 2002-2024, not all states; California file 7 MB; open | [read][lodes-d] [read][lodes-r] |
| Economic Census 2022 | Employment-size tables are national (some manufacturing by county); no ZIP files since 2012 | Establishments and firms | as programme | 2022 | [snippet][ec] |
| SUSB | County; **enterprise** size (whole-firm employment) | Firms | Noise to 2023, changes from 2024 | 2023 | [read][susb] |
| VIUS 2021 | Vehicles, by registration state; 49 states and DC; no government vehicles. No establishment frame | Commercial and personal trucks, vans, pickups | Sample survey | 2021; CSV 3.4 MB | [read][vius-m] [read][vius-d] |

**LODES firm size and age** [read][lodes-t]: `CFS01-05` = 0-19, 20-49, 50-249, 250-499, 500+ employees; `CFA01-05` =
0-1, 2-3, 4-5, 6-10, 11+ years. Only in WAC files, only job type JT02 (all private), data years 2011-2023 (technical
document 8.4), e.g. `[st]_wac_S000_JT02_[year].csv.gz`. Size is the **national firm's**, not the site's.

- **Licence.** Federal works, public domain [judgement]; no Census licence page found. The API needs a free key since
  May 2026 [snippet][key]; its terms require a non-endorsement notice and forbid using data to identify a business
  [read][tos]. Bulk files need no key.
- **2026 order.** Noise infusion is banned for new products; only coarsening and suppression remain. CBP's replacement
  is not decided; LODES noise continues until state agreements change [read][dao]. A third-party post says 2024 CBP is
  paused [snippet][pause].

**Large generators** (place these first)

| Source | Gives | How |
|---|---|---|
| OSHA 300A (ITA) | Name, street, ZIP, NAICS, annual average employees. 250+ non-exempt and 20-249 in listed industries; no coordinates | [read][osha] |
| FMCSA Company Census | Carriers: addresses, trucks, drivers; daily; no shipper-only firms | [snippet][fmcsa] |
| EPA Facility Registry | Name, address, coordinates, NAICS; state CSVs, monthly | [snippet][frs] |
| MSHA Mines | Quarries and mines, employment files; weekly. Coordinates not confirmed | [snippet][msha] |
| BTS NTAD | Intermodal freight terminals. HIFLD Open was shut in August 2025 | [snippet][ntad] |
| USPS | Free facility layer dates from 2022; current data is paid (about USD 4k a year) | [snippet][usps] |

**Combine** [judgement]: (1) county x NAICS x size from CBP, residuals from coarser NAICS and QCEW; (2) place large
sites from the point sources and subtract them; (3) allocate the rest to blocks with LODES jobs by sector, ZBP totals as
a second constraint; (4) add nonemployers from NES, mostly at homes; (5) pick points on buildings. **Quality:** good for
county counts and zonal jobs; fair to weak for which size sits in which zone.

**Traps.** LODES places jobs at the reported address: 44% of jobs are at multi-site employers, and (outside Minnesota)
the site is imputed; unreported worksites, common in government and schools, fall on the main address; construction
crews are elsewhere [read][lodes-r]. NES county is mostly the owner's mailing address [snippet][nes-f]. LODES has no
data for Michigan in 2022-2024 or Alaska in 2017-2024: check the state before relying on it [read][lodes-c].

## Australia

ABS pages returned HTTP 503 and data.gov.au 403 during this work, hence the many snippets.

| Source | Geography; industry; size | Unit; caveats | Latest; access; licence | How |
|---|---|---|---|---|
| ABS Counts of Australian Businesses | Cube 8: SA2 x industry **division** x size (7.7 MB). Cube 10: LGA. Cube 2: state x industry **class** x size. Non-employing, 1-4, 5-19, 20-199, 200+ | ABN-based business units, not establishments; one location per business; perturbed; market sector only | June 2026 (cubes dated 18 Dec 2026); xlsx; CC BY [memory] | [snippet][abs-r] [snippet][abs-meth] [snippet][abs-p] |
| Census place of work (POWP) by Destination Zone (DZN) | DZN nests in SA2; industry; persons by main job | Imputed where unclear; "no fixed address" code. **Census night was in lockdown** (Sydney, Melbourne) | 2021; dictionary says DZN is in TableBuilder **Pro**; who gets Pro free not confirmed | [snippet][powp] [snippet][covid] |
| Working Population Profile DataPacks | SA2 free; DZN not confirmed | as above | 2021; CC BY 4.0 (third-party statement) | [snippet][wpp] |
| ABN Bulk Extract | Name, status, type, state, postcode; **no industry, street or size** [memory] | Register entries, many inactive or investment vehicles [judgement] | Current; two 459 MB zips, ~6 GB XML; CC BY 3.0 AU | [snippet][abn] |
| G-NAF | Address points only | No activity | Open; CC BY 4.0 plus a mailing-list restriction | [snippet][gnaf] |
| Geoscape Buildings, Planning | National footprints, generalised zoning | Commercial, credit-based; Buildings API licence is internal use | Hub from about AUD 3,300 a year | [snippet][geos] |
| State zoning and land use | Vicmap Planning, NSW Land Zoning (CC BY); Queensland land use (state layer 2019) | Location weights only | Open | [snippet][zon] [snippet][qlump] |
| City establishment surveys | Melbourne CLUE: establishments and jobs by size (1-19, 20-199, 200+), industry, 2002-2024. Sydney Floor Space and Employment Survey 2022, block data. Perth survey 2022/24: published tables | Inner city only (Melbourne, Sydney): use in place of synthesis | Licences vary or unspecified | [snippet][clue] [snippet][fes] [snippet][lues] |

**Large generators:** Geoscience Australia waste facilities (points, CC BY 4.0) [snippet][ga]; Intermodal Terminals 2024
(polygons, CC BY 4.0) [snippet][imt]; National Pollutant Inventory facilities (points, ANZSIC, 2024-25, CC BY 4.0)
[snippet][npi]. Australia Post locations need an API key [snippet][aup]. Open quarry, port and distribution-centre
lists: not verified.

**Combine** [judgement]: cube 8 for small firms by SA2 (cube 2 splits divisions into classes); reassign the uncoded and
200+ businesses by hand or from large-site lists; fit to DZN jobs by industry; place with zoning and buildings.
**Quality:** fair for small businesses, weak for large multi-site employers, and jobs are five years old until the
2026 Census is released.

**Traps.** A retail chain or carrier appears once, at head office or main location. Profiled businesses sit in
"currently unknown" SA2 rows [snippet][abs-meth]. SA2 cells are perturbed, so small ones do not add up.

## Brazil

| Source | Geography; industry; size | Unit; caveats | Latest; size; access; licence | How |
|---|---|---|---|---|
| RAIS establishments | Municipality, **CEP**; CNAE 2.0 subclass; size band, active jobs, "negative RAIS" flag | Formal establishments; no name or street | 2025; open FTP, de-identified; microdata licence not stated (ministry site CC BY-ND) | [read][rais] [read][bd] |
| CNPJ register | Full address, CEP; main and secondary CNAE; head office/branch; status | Legal establishments, **no jobs**; size is the company's (micro, small, other). MEI flag in `Simples.zip` | Monthly; 7.8 GB zipped (Oct 2026), establishments 5.4 GB; no sign-up; no licence stated, federal open data is "free use" | [read][cnpj-l] [read][cnpj-g] [snippet][dec] |
| CNEFE 2022 | Every address with coordinates and a quality level 1-6 | Type only: 3 farm, 4 school, 5 health, 6 other purposes (11.7 million: shops, services and industry alike), 7 construction, 8 religious. Free-text name [snippet] | 2022; by state (SP 1.0 GB, MG 512 MB); licence not found | [read][cnefe-m] [read][cnefe-f] |
| CEMPRE (IBGE) | Municipality x CNAE (table 9528), no size; size x CNAE only to state (9529) | Local units; **excludes MEIs**; with 1-2 units jobs and pay are "x", counts kept | 2024; xlsx zip 7.5 MB; SIDRA | [read][cem] [read][cem-f] [snippet][sidra] |

**Large generators:** ANM SIGMINE mining-title polygons (titles, not operating quarries) [snippet][anm]; ANTAQ port
installations [snippet][antaq]; SINIR landfill layer, 2019 data [snippet][sinir]; Correios unit API only for contract
clients [snippet][corr]. Warehouses come from RAIS/CNPJ activity codes [judgement]. Intermodal terminals: not checked.

**Combine** [judgement]: RAIS is the base list (counts, class, jobs, CEP). RAIS cannot be joined to CNPJ by identifier,
so match on municipality x CEP x subclass to borrow an address; geocode on CNEFE (IPEA's `geocodebr`, R, MIT
[snippet][geobr]). Add MEIs from CNPJ at a calibrated activity share. Check against CEMPRE 9528. **Quality:** the best
of the three for formal establishments; informal business is absent.

**Traps.** CNPJ "active" includes dormant firms and home addresses of MEIs [memory]; 1.8 million establishments have no
activity code [read][cnpj-g]; CNPJ uses its own municipality codes [read][cnpj-g]. Jobs of contractors and public bodies
may be declared at an office, not the worksite [judgement]. The eSocial change breaks the RAIS series in 2022-23
[snippet][esoc]. CNPJ holds phones, e-mails and personal names: drop them [judgement].

## Worldwide fallback

| Source | Gives | Licence, access | How |
|---|---|---|---|
| Overture places | 88 million points (Dec 2026), Meta 63 million, BrightQuery 17 million, Microsoft, Foursquare; category tree, existence confidence. No employment. Own warning: duplicates, much junk, sparse attributes | CDLA-Permissive 2.0, Apache 2.0, CC0; cloud GeoParquet, bounding-box client | [read][ov-p] [read][ov-g] |
| Overture buildings | Footprints; class includes warehouse [snippet] | ODbL (share-alike) | [read][ov-a] [snippet][ov-b] |
| OpenStreetMap | Buildings, land use, places, many large sites | ODbL, share-alike; free extracts | [read][osm] [snippet][geof] |
| Foursquare OS Places | Places with closure date (already an Overture source) | Apache 2.0; **account and token** | [read][fsq] |
| GHSL built volume | 100 m, separate non-residential volume | CC BY 4.0 | [snippet][ghsl] |
| World Bank Enterprise Surveys | Borrowed size distributions; formal firms | Microdata needs registration | [snippet][wbes] |

**Combine** [judgement]: jobs or workforce total from the census, split over zones by non-residential volume; sizes from
a comparable country; activity and points from places, de-duplicated and filtered on confidence. **Quality:** locations
plausible, industry mix biased to shopfronts, sizes essentially guessed. Overture-only synthesis should say so.

## Not verified

Australia: DZN access tier, current ABS licence text, ABN fields, ABS perturbation rule. US: how dropped cells appear in
2023 ZBP files; 2024 CBP/LODES dates; whether LODES 2024 has firm size. Brazil: CNPJ, CNEFE and RAIS licence terms;
whether 2025 RAIS files still carry CEP (the column is in the Base dos Dados loader, coverage to 2025). Everywhere: no
independent test of synthesis accuracy was looked for.

[cbp-m]: https://www.census.gov/programs-surveys/cbp/technical-documentation/methodology.html
[cbp-l]: https://www2.census.gov/programs-surveys/cbp/technical-documentation/records-layouts/2020_record_layouts/county-layout-2020.txt
[zbp-l]: https://www2.census.gov/programs-surveys/cbp/technical-documentation/records-layouts/2019_record_layouts/zip_code_industry_detail_record_layout_2019.txt
[cbp-d]: https://www2.census.gov/programs-surveys/cbp/datasets/2023/
[zip]: https://www2.census.gov/api-documentation/using-data-census-gov-differences-in-zcta_zip-code-summary-levels.pdf
[nes-m]: https://census.gov/programs-surveys/nonemployer-statistics/technical-documentation/methodology.html
[nes-d]: https://www.census.gov/data/datasets/2023/econ/nonemployer-statistics/2023-ns.html
[nes-f]: https://www.census.gov/programs-surveys/nonemployer-statistics/about/faq.html
[qcew-s]: https://www.bls.gov/cew/classifications/size/size-data-info.htm
[qcew-d]: https://www.bls.gov/cew/downloadable-data-files.htm
[lodes-d]: https://lehd.ces.census.gov/data/lodes/LODES8/ca/wac/
[lodes-r]: https://www2.census.gov/ces/wp/2025/CES-WP-25-52.pdf
[lodes-t]: https://lehd.ces.census.gov/data/lodes/LODES8/LODESTechDoc8.4.pdf
[lodes-c]: https://lehd.ces.census.gov/doc/help/onthemap/OnTheMapDataOverview.pdf
[ec]: https://census.gov/programs-surveys/economic-census/year/2022/news-updates/releases.html
[susb]: https://www.census.gov/programs-surveys/susb/technical-documentation/methodology.html
[vius-m]: https://www2.census.gov/programs-surveys/vius/technical-documentation/methodology/2021-vius-methodology.pdf
[vius-d]: https://www.census.gov/data/datasets/2021/econ/vius/2021-vius-puf.html
[key]: https://content.govdelivery.com/accounts/USCENSUS/bulletins/41aaf23
[tos]: https://www.census.gov/data/developers/about/terms-of-service.html
[dao]: https://www.census.gov/newsroom/blogs/director/2026/08/understanding-the-new-disclosure-avoidance-policy.html
[pause]: https://github.com/robking07/webgis/issues/1
[osha]: https://osha.gov/sites/default/files/summary_data_dictionary.pdf
[fmcsa]: https://catalog.data.gov/dataset/company-census-file
[frs]: https://www.epa.gov/frs/frs-data-download-options
[msha]: https://www.msha.gov/mines-data-set
[ntad]: https://www.bts.gov/newsroom/bts-updates-datasets-national-transportation-atlas-database-fall-2025
[usps]: https://postalpro.usps.com/gis
[abs-meth]: https://www.abs.gov.au/methodologies/counts-australian-businesses-including-entries-and-exits-methodology/jul2021-jun2025
[abs-r]: https://www.abs.gov.au/statistics/economy/business-indicators/counts-australian-businesses-including-entries-and-exits/latest-release
[abs-p]: https://geo.abs.gov.au/arcgis/rest/services/Hosted/ABS_Economy_and_industry_by_2021_SA2/FeatureServer/0
[powp]: https://www.abs.gov.au/census/guide-census-data/census-dictionary/2021/variables-topic/location/place-work-powp
[covid]: https://www.abs.gov.au/census/guide-census-data/2021-census-overview/covid-19-and-census
[wpp]: https://www.abs.gov.au/census/find-census-data/datapacks
[abn]: https://data.gov.au/data/dataset/abn-bulk-extract
[gnaf]: https://data.gov.au/data/dataset/geocoded-national-address-file-g-naf/resource/09f74802-08b1-4214-a6ea-3591b2753d30
[geos]: https://geoscape.com.au/geoscape-hub/
[zon]: https://www.planningportal.nsw.gov.au/opendata/dataset/environment-planning-instrument-local-environmental-plan-land-zoning
[qlump]: https://www.qld.gov.au/environment/land/management/mapping/statewide-monitoring/qlump/qlump-datasets
[clue]: https://data.gov.au/data/en/dataset/74c9f3db-bfa2-4ff1-ae80-b01e34990aef
[fes]: https://www.cityofsydney.nsw.gov.au/research-reports/floor-space-employment-survey-2022
[lues]: https://www.wa.gov.au/government/document-collections/land-use-and-employment-surveys
[ga]: https://ecat.ga.gov.au/geonetwork/srv/api/records/495820b9-4a56-4409-9d1b-950589b50936
[imt]: https://data.gov.au/data/dataset/intermodal-terminals-imt
[npi]: https://www.data.gov.au/data/dataset/npi
[aup]: https://auspost.com.au/developers/page-data/openapi/partner/locations/overview/page-data.json
[rais]: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/microdados-rais-e-caged
[bd]: https://raw.githubusercontent.com/basedosdados/pipelines/main/models/br_me_rais/br_me_rais__microdados_estabelecimentos.sql
[cnpj-l]: https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf
[cnpj-g]: https://apipj.com.br/dados-abertos-cnpj
[dec]: https://planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm
[cnefe-m]: https://biblioteca.ibge.gov.br/visualizacao/livros/liv102063.pdf
[cnefe-f]: https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF/
[cem]: https://biblioteca.ibge.gov.br/visualizacao/livros/liv102287.pdf
[cem-f]: https://ftp.ibge.gov.br/Economia_Cadastro_de_Empresas/2024/
[sidra]: https://sidra.ibge.gov.br/pesquisa/cempre/tabelas
[anm]: https://www.gov.br/anm/pt-br/assuntos/acesso-a-sistemas/portal-sigmine
[antaq]: https://www.gov.br/antaq/pt-br/central-de-conteudos/informacoes-geograficas
[sinir]: https://cnmp.mp.br/portal/institucional/3-noticias/todas-as-noticias/15644-comissao-do-meio-ambiente-convida-secretario-do-mma-para-falar-sobre-inovacoes-de-sistema-de-informacoes-que-trata-da-gestao-dos-residuos-solidos
[corr]: https://www.correios.com.br/atendimento/developers/manuais/manual-api-busca-agencias
[esoc]: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/rais/rais-2023/sumario-executivo_rais-2023.pdf
[geobr]: https://ipeagit.github.io/geocodebr
[ov-p]: https://docs.overturemaps.org/guides/places/
[ov-g]: https://docs.overturemaps.org/getting-data/
[ov-a]: https://docs.overturemaps.org/attribution/
[ov-b]: https://docs.overturemaps.org/schema/reference/buildings/types/building_class/
[osm]: https://www.openstreetmap.org/copyright
[geof]: https://download.geofabrik.de
[fsq]: https://docs.foursquare.com/data-products/docs/access-fsq-os-places
[ghsl]: https://ghsl.jrc.ec.europa.eu/documents/GHSL_Data_Package_2023.pdf
[wbes]: https://www.enterprisesurveys.org/en/data-access-protocol
