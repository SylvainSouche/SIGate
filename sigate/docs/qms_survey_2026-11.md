# QMS survey of 2026-11-07: what was added, what failed, what to check by hand

Written 2026-11-07 after going through three files supplied by the project owner: `SIGate_QMS_analyse_complete.zip` (50 captured GetCapabilities files and notes by country), `qms_sigate_priorite.zip` (priority notes for 17 countries) and `audit_captures.csv` (title, fees and access constraints of each capture).

Every status below was produced by running SIGate's own parsers against the live service from the development machine on 2026-11-07, unless it says otherwise. "Answers" means a capabilities document that SIGate could read and that listed layers or feature types. It does **not** mean the data was inspected, or that the licence was read.

The survey was produced without knowledge of what SIGate already seeded. It called Bavaria "BKG only" and Slovenia "absent"; both were already covered (LDBV and LfU Bayern, GURS and ARSO).

## 1. What was added to the seed

Countries SIGate already had were enriched first, then the other confirmed services were added. Counts are layers (WMS, WMTS) or types (WFS), as read from the capabilities.

| Country | Source (key) | What | Notes |
|---|---|---|---|
| Germany | LDBV Bayern (`ldbv_by`) | WMTS Geobasisdaten (6 layers) | The survey's own capture recorded no working address; `geoservices.bayern.de/od/wmts/geobasis/v1/…` answers |
| Spain | IGN España (`ign_es`) | PNOA, IGN-Base, MTN raster map, MDT elevation (WMTS); MDT, PNOA, admin units (WMS) | Beyond the survey: MTN, MDT and the WMS variants |
| Spain | ICGC (`icgc_es`) | base map (12), orthophoto series (126), topography (34), 100 summits | Added to the existing avalanche entries |
| Spain | ITACyL, geoEuskadi, IDENA Navarra, OAPN, IDEAragón | orthophotos (43), cartography with slope/aspect (117), Navarra IDE (about 1,300), park limits (2), Aragón (4 services, about 730 layers) | OAPN only works over http, see section 2 |
| France | CRAIG (`craig_fr`) | elevation with relief, hillshade, **slope** (10), addresses, cadastre, open WMS (154), open WFS (147) | Not in the survey as endpoints |
| Austria | Wien, Vorarlberg, Steiermark, Oberösterreich | city open data (375 WMS, 377 WFS), aerial photos by year (36), historical cadastre (1), INSPIRE view (30) | |
| Italy | Bolzano (`bolzano_it`) | Geoservices 1 and 3, WMS and WFS (277, 208, 143, 126) | Mostly CC0 per the OSM wiki |
| Italy | Trento, Lombardia | `stem` workspace (101 WMS, 68 WFS); orthophoto 2021 | |
| Switzerland | Valais, Uri, Geneva | avalanche FeatureServer and WMS; whole geoportal (614 WMS, 467 WFS); orthophoto 2023 | Valais and Uri came from the earlier avalanche survey |
| Norway | Kartverket, NVE | topographic WMS (227) and WMTS (4); Defence release/runout areas | |
| Iceland | `lmi_is` | WMS (550), WMTS (51), tile cache (28, includes DEM slope in percent) | Terms: see section 3 |
| Hungary, Slovakia, Czechia, Poland, Greece, Bulgaria | Lechner, ZBGIS, ČÚZK, GUGiK, Ktimatologio, AGKK, ExEA | see `sources.md` | Slovakia: 12 WMS and 2 WMTS answer from here, although the survey's sandbox timed out |
| Ecuador, Argentina, Peru, Chile | IGM, IGN, IIAP, IDE Chile (14 thematic WMS), Ministerio de Energía | see `sources.md` | The 14 Chile services are mostly single-layer social infrastructure |

Everything that answered with layers and needs no registration was added, including the 14 single-layer Chile services (added because you asked for all confirmed ones; they are mostly of little outdoor interest).

## 2. Failures and what I found (check these by hand)

"Checked by hand" is what I suggest you try in a browser or in QGIS, since my machine's network may differ from yours.

| What | What I saw | Likely cause | Check by hand |
|---|---|---|---|
| **GURS Slovenia** (`ipi.eprostor.gov.si`, 4 seeded gateways) | HTTP 403 (a plain Apache page) for browser-like clients; 407 "proxy authentication" for others. Worked on 2026-10-07 | Probably something on this machine's network, because a 407 comes from a proxy. GURS also has services that need a registration, which could be a change of access rules | Open `https://ipi.eprostor.gov.si/wms-si-gurs-dts/ows?SERVICE=WMS&REQUEST=GetCapabilities` from another network and in QGIS. Read https://www.e-prostor.gov.si/dostopi/javni-dostop/ |
| **Tirol** (`gis.tirol.gv.at`, 7 seeded gateways) | Connection reset after about 1.7 s. It worked earlier the same day, including real queries | Possibly a temporary block after my health check sent ten parallel requests, or maintenance. The main Tirol site answers | Retry in an hour. If it still resets, try from another network. SIGate itself talks to it one request at a time |
| **ARSO Slovenia** (7 WMTS) | The server returns a Slovenian page: "Some parts of the ARSO GIS portal are temporarily unavailable" | Planned or unplanned maintenance. It answered earlier today | Retry later |
| **swisstopo WFS** (`wfs.geo.admin.ch`) | The host name does not exist (no DNS answer from any public resolver) | **Deprecated address.** Already noted as dead in earlier sessions; it is still in the seed | Confirm there is no replacement on https://docs.geo.admin.ch/, then the seeded entry can be removed |
| **Romania ANCPI** (`geoportal.ancpi.ro`) | The host name does not exist (no DNS answer from any resolver). The INSPIRE geoportal still lists addresses under it | Retired or moved. The catalogue entries are stale | Ask ANCPI (office@ancpi.ro) or look for the current INSPIRE view services; the three addresses in the survey cannot be used |
| **CRIGE PACA** (`geoservices.crige-paca.org`) | The host name does not exist. The successor portal, `www.datasud.fr`, answers but its GeoServer paths time out | **Deprecated address**; the data moved to DataSud | The service addresses are probably in the DataSud QGIS plugin source (`gitlab.datasud.fr/region-sud/qgis-plugin`) or on a layer's page in the DataSud catalogue |
| **MeteoChile** (`geonode.meteochile.gob.cl`) | Over http port 80 the connection fails with a TLS error; over https it answers with a capabilities document that names **no layer**. The survey's 165 KB capture also has none | Misconfigured or empty GeoServer ("My GeoServer WMS") | Open the GeoNode in a browser and see whether any layer is published for WMS |
| **Spain MITECO/MAPA "Paisaje"** (`wms.mapama.gob.es`, now `wms.miteco.gob.es`) | The certificate is issued for `wms.mapa.gob.es` and the server does not send its intermediate certificate, so verification fails in Python and OpenSSL. With verification switched off for diagnosis only, the server answered a .NET error ("object reference not set") to a plain GetCapabilities | Server misconfiguration; browsers may still work because they fetch the missing certificate. The service may also need particular parameters | Open `https://wms.mapa.gob.es/sig/Biodiversidad/Paisaje/wms.aspx?request=GetCapabilities&service=WMS` in a browser and in QGIS. Not seeded |
| **OAPN Picos de Europa** (`sigred.oapn.es`) | https fails certificate verification (intermediate certificate missing); plain http answers with 2 layers | Same kind of misconfiguration | Seeded over **http**. If a browser accepts the https address, we can switch |
| **Argentina IGN** (`wms.ign.gob.ar`) | A DNS failure and a timeout on the first attempts; answers now with 192 layers, in about 5 s | A transient network blip, plus a slow server | None needed unless it fails again |
| **Bulgaria ExEA** | The http address resets the connection; https answers (39 layers) | The survey recorded http | Seeded over https |
| **Monaco** (`geoportail.gouv.mc`) | HTTP 403 "Request Rejected" with a support id, then a redirect to `urbamonaco.gouv.mc` | A web application firewall blocking automated requests | Try the geoportal in a browser and look for its service page |
| **Liechtenstein** (`map.geo.llv.li/geoserver/ows`) | 404 | I guessed this address; the portal was not searched | Look for the service list on the Liechtenstein land-survey site |
| **Geneva SITG** | The vector base-plan service (`sitgags2/…FOND_PLAN_SITG`) now redirects to the canton's home page. `ORTHOPHOTOS_COLLECTION` answers HTTP 499. The 2023 orthophoto answers | Services moved or retired | The seeded orthophoto 2023 works. Look at the SITG catalogue for the current vector services |
| **MINVU Chile** (`ide.minvu.cl/server/…`) | Returns an ArcGIS Hub web page ("Geoportal Open Data Minvu"), not a service | The REST address in the survey is a portal page | Look for the current ArcGIS REST address in the Hub |
| **Chile MMA biodiversity and Bienes Nacionales** | The survey's captures are "Server-unavailable!" and an HTML 404 page | Down or moved when captured | Not retested; the addresses were not recorded in a form I could use |
| **Kärnten** | The old orthophoto WMTS (`gis.ktn.gv.at/tilecache/Ortho_2013_2015/…`) is a 404. No current endpoint found | Retired; the KAGIS licence is discussed on the OSM mailing list (2021) | Check the KAGIS portal for current OGD services and terms |
| **Baden-Württemberg (LGL)** | The `owsproxy.lgl-bw.de` address I tried returns HTTP 500 | I did not find the exact address of the topographic map service | The services are listed at `geodatendienste.lgl-bw.de`; open data under dl-de/by-2.0 |
| **Vorarlberg** | The INSPIRE map file and two terrain map files tried answer with **no layers**; only the aerial-photo map file has layers | Wrong map file names | Look at the VoGIS geoservices page for current map files |
| **BEV Austria** | The orthophoto and DGM WMS need a registration; the INSPIRE record's address carries a customer key | By design | Register at BEV; I did not use or store the key |
| **Czechia** | `ZTM` and `ZABAGED` WMS answer HTTP 400 on the addresses I tried; the orthophoto and DMR 5G services work | Wrong addresses | See the ČÚZK services list |
| **Poland** | The orthophoto WMS is a 404 and a TOPO WMS is a 401 (authentication); the orthophoto WMTS and shaded relief work | Different addresses or access rules | See https://www.geoportal.gov.pl/en/services/ |
| **Regione Piemonte BDTRE WMS** (6 of 11) and **geodienste.ch** | Timed out or failed DNS in my parallel health check, fine one request at a time | Transient load and a DNS blip | None |

## 3. Terms of use

`audit_captures.csv` has the fees and access-constraint fields of each capture. Most services declare **nothing** there, and an empty field is not a licence. Clear statements I saw:

| Service | Stated |
|---|---|
| Bavaria | free, attribution required, CC BY 4.0 |
| Spain IGN | no conditions, CC BY 4.0 (per the survey's note) |
| OAPN | CC BY-SA 3.0 ES |
| ICGC | "http://www.icgc.cat/condicions", copyright |
| Argentina IGN | free reuse and redistribution |
| Bulgaria cadastre | no conditions apply |
| Iceland | fees "no"; points to https://www.natt.is/en/resources/open-data (not read) |
| Slovakia | CC BY 4.0 per the office's services page |
| Hungary Lechner | part of the offer is contractual; only the public INSPIRE endpoints were found open |
| South Tyrol | CC0 for most layers, per the OSM wiki |

I did not read any licence document.

## 4. Seed health check

All 195 gateways of the seed that need no authentication were run through the plugin's parsers.

- 165 answered in the first, parallel run; 30 did not.
- Re-tested one at a time with a retry: 6 more answered (the Regione Piemonte BDTRE WMS, which had timed out), leaving 24.
- Of those 24, five are geodienste.ch gateways whose DNS lookup failed in both runs but which answered HTTP 200 when requested directly a minute later (checked with curl, not re-run through the parsers), so I count them as a transient local DNS failure.
- That leaves **19 not answering**: GURS (4), Tirol (7), ARSO (7) and the swisstopo WFS (1), all described in section 2. So 171 answered through the parsers, plus the 5 geodienste.ch ones confirmed directly.

## 5. Two defects found on the way (both fixed)

- A service address containing an accented character (Chile's energy service, `Visor_IDE_Energía`) made the HTTP helper fail before sending. It is now percent-encoded.
- Earlier in the session, a very large geometry in a WFS response and unpaged Atom feeds had caused a parse failure and an endless loop; both fixed and recorded in `dev_workflow.md`.

## 6. Not looked at

Peru GEOIDEP, Bolivia, Greenland (the survey's file is a JSON list, not a service), Kosovo, Montenegro, Romania beyond ANCPI, the Catastro INSPIRE WMS of Spain (HTTP 400 in the survey), and any service that needs authentication.
