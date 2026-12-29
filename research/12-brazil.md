# Brazil: data, surveys, models and practice for urban commercial vehicle modelling

Researched 2026-12-28. **[read]** = I opened the source and it says so. **[snippet]** = only a search result or
abstract. **[memory]** = from my own knowledge, not checked.

## Findings

1. **Establishments can be rebuilt from open data, but no single source is enough.** RAIS has jobs, activity and
   postcode (CEP) but no name or street address; the CNPJ register has address and activity but no jobs; CNEFE has
   every address point but no activity code. A package needs an establishment synthesis step that joins the three.
2. **Vehicle and tour behaviour is the gap.** I found no open Brazilian source of commercial vehicle tours, no rates
   for service trips by vans and utes, and no open GPS set. Published rates cover goods *deliveries* to shops, food
   and construction sites, mostly in Minas Gerais.
3. **Fiscal documents are the best trip record that exists and are not open.** MDF-e is a vehicle trip and CT-e a
   delivery. Belo Horizonte's metropolitan plan got them by agreement with the state treasury.
4. **One city-scale freight OD survey has a published design and database:** São Paulo (about 3,000 establishments,
   2015-2017). Its sample fell short in several strata and its download link now fails, but the São Paulo model holds a
   copy (see "The São Paulo database" below).
5. **Motorcycles should be a vehicle class of their own** (delivery and motofrete only, to avoid double counting
   commuting and moto-taxi already in the person model).
6. **I found no existing Brazilian package or tour-based urban model in regular use.** One study applies a tour-based
   goods model to Santo André (SP) [snippet]
   (https://www.researchgate.net/publication/382277538_Urban_freight_assessment_as_an_instrument_to_improve_urban_policies_in_the_city_of_Santo_Andre_state_of_Sao_Paulo_Brazil).
   GitHub searches for Brazilian freight generation code returned nothing.

## Data a city of 0.2 to 2 million can get

| Source | Newest | Geography | Vehicle or industry detail | Access | Source, how checked |
|---|---|---|---|---|---|
| CNPJ register | monthly; Oct-Nov 2026 | address, CEP | CNAE primary and secondary, status, firm size class, MEI flag; no jobs | free, no sign-up; ~7.8 GB zipped | [1] layout read; [2] dates, size snippet |
| RAIS establishments | 2025 | municipality, CEP | CNAE 2.0 subclass, size band, active jobs | open FTP, de-identified | [3] year snippet; [4][5] read |
| CNEFE 2022 | 2022 | point (quality flag) | 8 address types, free-text establishment name; no CNAE, no jobs | open | [6] snippet; [7] read |
| Census 2022 | 2022 | tracts; sample microdata | population, households | open; finer microdata is controlled | [8] read (release); access snippet |
| Senatran fleet | Oct 2026 | municipality | type, species, axles, fuel, make/model | open spreadsheets | [9] read |
| ANTT RNTRC | Apr/May 2026 | not confirmed | registered hire carriers and vehicles | open, CC-BY | [10] snippet |
| ANTT CIOT | monthly | municipality OD | hire operations by 4-digit cargo code; no vehicle paths | open, aggregated | [11] snippet |
| DNIT PNCT | volumes estimated for 2023 | federal road segment | classified counts and weights at stations | open | [12] read; [13] read |
| ARTESP (São Paulo state) | Dec 2026 | counter location (road, km) | daily and hourly: motorcycle, car, commercial; toll plaza traffic | open, CC-BY | [14] read |
| ANTT toll plazas | 2026 | plaza | axle category and vehicle type | open, CC-BY | [15] snippet |
| Belo Horizonte radar counts | page updated 2023 | lane | by vehicle type (classes not shown) | open, CC-BY | [16] read |
| MDF-e, CT-e, NF-e | live | OD, plates | vehicle trip, delivery, invoice | tax secrecy; agreement only | [17] read |
| Overture places | 2026 releases | point | category, confidence | CDLA/Apache | [18] read |

Notes that matter for the design:

- **RAIS** microdata keeps `CEP Estab`, size and CNAE subclass in the loader used by Base dos Dados [read] [5]. It
  covers formal employment only, so self-employed tradespeople and MEIs without staff are largely missing [memory].
  CAGED adds monthly hires and dismissals and is less useful for a base year.
- **CNPJ** includes dormant and home-registered micro-firms even among "active" ones [memory]. A November 2026 load
  had 28.7 million active establishments [snippet] [2], so filtering is essential.
- **CNEFE** files carry `LATITUDE`, `LONGITUDE`, `NV_GEO_COORD`, `COD_ESPECIE` and `DSC_ESTABELECIMENTO` [read] [7].
  Commerce, services and industry all fall under one "other purposes" type. IPEA's `geocodebr` (R and Python)
  geocodes addresses against CNEFE [read] (https://github.com/ipea/geocodebr), so CNPJ points are cheap to get.
- **Senatran** classes do not separate a privately used pickup from a working one; `caminhonete` is registered as a
  cargo vehicle [memory].
- **RNTRC** and **CIOT** cover paid carriage, not own-account vehicles [memory for RNTRC]. CIOT became mandatory for
  all paid road freight in May 2026 [snippet] [11]. The ANTT portal refused my connection.
- **ARTESP** counts are mostly on state highways. One 2026 record shows 459,671 motorcycles in one day in one
  direction and none the other way [read], so automated counts need screening.
- **DNIT**'s national OD survey of 2016-2017 (300 stations) is rural and interurban [snippet]
  (http://servicos.dnit.gov.br/dadospnct/PesquisaOD/BaseDeDados). DNIT warns against using modelled volumes in
  urban areas without care [snippet] (http://servicos.dnit.gov.br/dadospnct/Modelagem).
- **OSM and Overture:** I found no comparison with CNEFE, CNPJ or RAIS for Brazil. Overture itself warns of
  duplicates and junk [read] [18]. A forum check of 308 places in Salvador found 63% correct [snippet]
  (https://community.openstreetmap.org/t/overture-maps-first-dataset-release/101702?page=3).
- **GPS/telematics:** no open set found. Academic work has used private tracking data [snippet]
  (https://www.oasisbr.ibict.br/vufind/Record/USP_cf480c61c5b84e46e45a3b87ed599a0e).

## The São Paulo database

Read on 2026-12-28 from the copy that the São Paulo model holds (CET's published download, no explicit licence):

- 3,001 companies with 3,187 establishments, by 17 sectors, size and band of employees, with expansion factors.
- For companies' own vehicles: trips a day, km a trip, stops a trip, and the fleet by type (motorcycle, utility vehicle,
  VUC and larger trucks). 1,041 companies give all three; 409 of them run utility vehicles only.
- 12,424 shipments and receipts with vehicle type, time band (8 a day) and the zone at the other end, of 49 inside the
  city; by the weights, 34% go by utility vehicle, 28% by VUC and 14% by motorcycle.
- Company averages, not vehicle diaries: no order of stops, no times of single vehicles. It covers service
  sectors, but asks about the goods that they move, not about service calls. It dates from 2015-16.
- The 2023 household survey can't fill that gap: 990 car drivers made a work stop away from their usual workplace, only
  100 of them two or more, and nothing tells a van from a car.
- Used on 2026-12-28 in trials/sao_paulo. Truck tours follow the square root of a site's jobs by industry (51% of the
  variation in firms left out of the fit); van tours hardly follow jobs at all (8%). The deliveries that fleets state are
  2.7 times those that businesses say they receive, for small trucks.

## Surveys of urban goods movement

| Survey | Content and sample | Open? |
|---|---|---|
| São Paulo freight OD (CET/ANTP, World Bank), from 2015 | establishments by 17 sector groups and 3 sizes, from RAIS 2011; target 3,050, 3,006 started; shipments and receipts for one day, with vehicle type, time band, CEP or zone | database published 2017 [19]; link now 404 |
| Metrô SP OD 2017, external | 129,579 trucks counted and 13,986 truck interviews at cordon highways | report open [20] |
| Metrô SP OD 2023 | household report has no freight; classified cordon counts were planned | 2023 truck results not found [21] |
| Belo Horizonte metro, 2002 | truck interviews at the cordon; 32% of trucks only passing through | summarised in [17] |
| Belo Horizonte shops, published 2016 | 300 bars/restaurants, 39 supermarkets | paper only [22] |
| Nine cities, delivery survey | 860 establishments (650 used) | paper only [23] |
| Rio de Janeiro metro (PDTU) | has a truck OD component | only an academic description found [snippet] [24] |

Lessons from São Paulo [read] [25]: large firms were under-represented; 47% of responding facilities reported
receipts only; few gave shipment shares by vehicle type. The design is still a good template for calibration data.
I found nothing on a current freight survey in Campinas or Rio.

## Published generation models

**Belo Horizonte, freight vehicle trips attracted per day** [read] [22]. A = floor area in m², F = employees,
C = checkouts. No intercept.

| Type (domain) | Day | Per m² (R²) | Per employee (R²) | Per checkout (R²) |
|---|---|---|---|---|
| Bars, snack bars, restaurants (45-400 m², 1-21 staff) | Tue | 0.0144 (0.82) | 0.189 (0.68) | - |
| Same | Fri | 0.01152 (0.82) | 0.1512 (0.68) | - |
| Small markets (100-1,900 m²) | Fri | 0.0131 (0.84) | 0.1867 (0.46) | 1.8815 (0.56) |
| Supermarkets (2,300-6,700 m²) | Fri | 0.0046 (0.74) | 0.1669 (0.75) | 1.8222 (0.58) |

The same paper gives coefficients by city district that differ widely (supermarkets per m²: 0.003 to 0.016).

**Nine cities, deliveries per week = b0 + b1 area + b2 employees** [read] [23], OLS. The paper's text is
inconsistent about the functional form and area units are unclear; check before using.

| Sample | n | b0 | b1 area | b2 employees | R² |
|---|---|---|---|---|---|
| All | 650 | -0.22 | 0.07 | 0.39 | 0.46 |
| State capitals | 285 | -0.18 | 0.08 | 0.41 | 0.52 |
| Other cities | 361 | -0.20 | 0.02 | 0.44 | 0.40 |
| Larger cities | 160 | 0.69 | -0.19 | 0.56 | 0.51 |
| Medium cities | 373 | -0.42 | 0.17 | 0.26 | 0.47 |
| Small cities | 124 | 0.59 | -0.40 | 1.06 | 0.41 |

**Older national set**, reviewed in [22] with coefficients: Campinas (Marra 1999, commodity based), Rio (Melo 2002;
Campos and Melo 2004), São Paulo (Silva and Waisman 2007, bars and restaurants, n=30: trips = 2.9634 + 0.0446 area;
trips = 1.9719 + 1.4590 employees; the time unit is not stated in the table). **Construction sites**, Belo Horizonte,
linear and GLM models with coefficients [read] [26]. Other work covers supermarkets and shopping centres in Rio and
Brasília [snippet].

All are establishment attraction (and a few production) models from small samples. None gives tour length, stops per
tour, departure time distributions as a model, vehicle choice, or service trips.

## How cities' plans and models treat trucks and vans

- The federal PlanMob guide lists cargo as a likely theme only for cities above 250,000, and gives little on how to
  diagnose it (IDB/UFMG review, 2018) [read] [27].
- Practice seen: cordon counts and interviews (São Paulo), a truck OD from fiscal documents (Belo Horizonte metro,
  2017 data) [17], and terms of reference asking for classified counts, a freight OD survey and generation and
  distribution models (Sorocaba) [snippet] (https://www.urbes.com.br/uploads2/PDTUM_CAMARA_SITE.pdf). This is
  aggregate, truck-matrix modelling. I did not survey enough plans to say how common each is.
- The Belo Horizonte method infers vehicle class from load weight (motorcycle up to 50 kg, pickup, van, VUC, rigid,
  articulated), because the vehicle type field is often blank. Own-account movements inside one municipality need no
  MDF-e or CT-e, so trips there are reconstructed from invoices [read] [17].

**Policy questions a package should be able to answer**

- Restriction zones by time of day. São Paulo's ZMRC bans trucks weekdays 05:00-21:00 and Saturdays 10:00-14:00;
  registered VUCs may enter at any time [read] [28]. VUC limits are 7.20 m by 2.20 m in São Paulo [snippet]
  (https://brasil.perfil.com/carros/nem-todo-caminhao-pode-rodar-em-sao-paulo-veja-as-regras-e-os-horarios-proibidos.phtml)
  and 6.30 m in Campinas [snippet] (https://www.ciespcampinas.org.br/import/files/Resolucao_1612011_Emdec_Restricao_Caminhoes_Campinas.pdf).
  Vehicle classes and their access rules must therefore be user-defined.
- Vehicle substitution (truck to VUC), night delivery, loading bays and through-truck diversion: named in São Paulo,
  Curitiba and Belo Horizonte plans [snippet] (https://drive.prefeitura.sp.gov.br/cidade/secretarias/upload/transportes/pdf/PlanMob/PlanMobSP2015.pdf,
  https://ippuc.org.br/storage/uploads/f01a0a1b-647d-4dc8-8265-7b2250502cfc/planmob_-_anexo_iv.pdf).
- Informal carriage: an industry-funded study puts 43% of road freight by value as informal [snippet]
  (https://www.fenatac.org.br/post/informalidade-no-frete-responde-por-43-do-mercado-e-gera-perda-de-r-32-bilh%C3%B5es-em-tributos).
  No urban figure found. Registers will under-count it, so calibration to counts is needed.

**Motorcycles**

- Fleet: 38.4 million nationally, June 2026 [snippet]
  (https://www.autodata.com.br/noticias/2026/07/27/frota-de-motocicletas-cresce-47-em-dez-anos-e-chega-a-384-milhoes-no-brasil/130688/).
- São Paulo metro: household motorcycles up 50% to 935,000 and motorcycle person trips up 16% to 1.23 million a day,
  2017 to 2023 [read] [21].
- 2025 (IBGE, experimental): 325,000 people delivering through apps as their main job (all vehicle types), up 18.6%
  in a year; 405,000 motorcycle drivers working through platforms (includes moto-taxi) [read] [29].
- No motorcycle delivery trip or tour rates were found. This is a data gap, not a reason to drop the class.

## What this means for a package

**Realistic minimum input, any Brazilian city**

1. Zones and network (OSM) with skims.
2. Establishments synthesised from RAIS (jobs, size, CNAE, CEP), placed with CNEFE; CNPJ as a second source.
3. Households and population from the 2022 census.
4. Senatran municipal fleet as a control total for trucks and motorcycles.
5. A handful of classified counts, ideally by hour, for calibration (city radar, state agency, DNIT, or manual).
6. Default generation and tour parameters shipped with the package, clearly labelled as borrowed.

**Optional, if the city has them:** an establishment survey (São Paulo design), a treasury agreement for MDF-e,
CT-e and NF-e, cordon interviews for through and external trucks.

**Missing, so the package must borrow or assume:** service and trade trips by light vehicles; van and pickup use by
activity; stops per tour, tour duration and departure times; vehicle type choice; motorcycle deliveries; parcel
deliveries to homes; own-account fleets and informal carriers; external and through trucks.

**Design consequences:** (a) parameters must be replaceable one by one and updatable by calibration to counts;
(b) establishment synthesis should be seeded and part of the package, since it is the step every Brazilian user
would otherwise write; (c) delivery attraction rates can start from the Minas Gerais models but should be flagged as
such; (d) truck and motorcycle counts can constrain totals, light commercial traffic cannot be read from counts.

## Not established

- RNTRC columns and municipal detail; whether the São Paulo freight database can still be downloaded.
- 2023 truck results for the São Paulo cordon.
- Classes in the Belo Horizonte radar counts and in the ARTESP toll files.
- Any survey of commercial light vehicle or service trips anywhere in Brazil (searched, not found).
- A current review of how many mobility plans include a freight model.

## Sources

1. https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/ and layout
   https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf
2. https://leads.contasks.com.br/guias/base-de-cnpj-da-receita-federal ,
   https://eencia.com.br/blog/dados-abertos-cnpj-receita-federal
3. https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/rais/rais-2025/apresentacao-rais-2025.pdf
4. https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/microdados-rais-e-caged
5. https://github.com/basedosdados/pipelines/blob/main/pipelines/datasets/br_me_rais/constants.py
6. https://www.ibge.gov.br/estatisticas/sociais/populacao/38734-cadastro-nacional-de-enderecos-para-fins-estatisticos.html
7. https://github.com/pedreirajr/cnefetools/blob/main/vignettes/articles/read_cnefe.Rmd
8. https://github.com/ipea/censobr (v1.0.0, 2026-09-21)
9. https://www.gov.br/transportes/pt-br/assuntos/transito/conteudo-Senatran/frota-de-veiculos-2026
10. https://dados.antt.gov.br/dataset/rntrc-veiculos
11. https://dados.antt.gov.br/dataset/4f063df4-e2cc-41f3-8e2a-41dbea80db6f/resource/8c984506-ac7c-4835-b0d8-ed3a49b096e6/download/dicionario-de-dados-ciot.pdf
12. https://geoportal.infrasa.gov.br/ontl/rodoviario/
13. https://www.gov.br/dnit/pt-br/assuntos/planejamento-e-pesquisa/planejamento/contagem-de-trafego
14. https://dadosabertos.artesp.sp.gov.br/dataset/volume-de-trafego
15. https://dados.antt.gov.br/dataset/volume-trafego-praca-pedagio
16. https://dados.pbh.gov.br/dataset/contagens-volumetricas-de-radares
17. https://www.agenciarmbh.mg.gov.br/wp-content/uploads/2022/10/Plano-de-Logistica-de-Cargas-PLANMOB-RMBH.pdf
18. https://docs.overturemaps.org/guides/places/
19. https://diariodotransporte.com.br/2017/07/21/cet-sp-divulga-base-de-dados-da-pesquisa-origem-e-destino-de-cargas-de-sp/
20. https://transparencia.metrosp.com.br/sites/default/files/S%C3%8DNTESE_OD2017_ago19.pdf
21. https://transparencia.metrosp.com.br/sites/default/files/MetroSP_OD2023_Ebook_V10_compacto.pdf and
    https://transparencia.metrosp.com.br/sites/default/files/PESQUISA%20OD%202023.pdf
22. https://transportes.anpet.org.br/anpet/article/download/1058/591 (Oliveira et al., Transportes 24(2), 2016)
23. https://www.mdpi.com/2071-1050/14/16/10300 (Sustainability 14(16), 2022)
24. https://www.maxwell.vrac.puc-rio.br/24597/24597_4.PDF
25. http://files-server.antp.org.br/_5dotSystem/download/dcmDocument/2016/02/24/B00BB2C9-B4C0-4F4E-B469-55079FD6CBDC.pdf
26. https://transportes.anpet.org.br/anpet/article/download/1885/852/11503 (Oliveira et al., Transportes 28(5), 2020)
27. https://repositorio.ufmg.br//bitstreams/e9d13947-1cc7-4622-bb0b-e20d49bb58da/download
28. https://www.cetsp.com.br/perguntas-frequentes.aspx
29. https://agenciadenoticias.ibge.gov.br/media/com_mediaibge/arquivos/ffb0b532fc6993f131b6eef6dae73bf5.pdf
