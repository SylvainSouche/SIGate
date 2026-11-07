# Service catalog report

Built 2026-11-07T13:15:26 from the seed of 52 sources. The database is `catalog/sigate_catalog.sqlite`; see `catalog/README.md` for the schema and example queries. It holds **layer names and service descriptions, never data**.

## In numbers

| | |
|---|---|
| Entities (organisations) | 52 |
| Services that answered | 274 |
|  of which seeded | 176 |
|  of which found by address pattern (siblings) | 90 |
|  of which found by search (leads) | 8 |
| Seeded services not answering at build time | 19 |
| Layer / feature-type names | 16625 |
| Directory entries listed (ArcGIS servers) | 1154 |
| CSW metadata catalogues found | 12 |
| Documents (local PDFs and links) | 1002 |

## Services and layers by protocol

| Protocol | Services | Layers or types |
|---|---|---|
| WMS | 130 | 7844 |
| WFS | 64 | 6978 |
| WMTS | 51 | 1649 |
| ARCGIS_REST | 14 | 140 |
| CSW | 12 | 0 |
| ATOM | 3 | 14 |

## Other service types the same entity offers (found, not yet seeded)

An entity that was seeded with one protocol and also answers with another one, by the address patterns of its server software or from a lead. Counts are layers or types as read from the capabilities.

| Country | Source | Seeded with | Also offers |
|---|---|---|---|
| Argentina | `ign_ar` | WMS | WFS ×1 (192) |
| Austria | `ooe_at` | WMS | ARCGIS_REST ×1 (30) |
| Austria | `salzburg_at` | WMS | ARCGIS_REST ×2 (7), WMTS ×1 (1) |
| Austria | `vorarlberg_at` | WMS | CSW ×1 (0) |
| Bulgaria | `agkk_bg` | WMS | ARCGIS_REST ×1 (5), WFS ×1 (26) |
| Bulgaria | `exea_bg` | WMS | WFS ×1 (39) |
| Chile | `energia_cl` | WMS | ARCGIS_REST ×1 (39) |
| Chile | `idechile_cl` | WMS | CSW ×1 (0), WFS ×14 (40), WMTS ×14 (40) |
| Czechia | `cuzk_cz` | WMS, WMTS | ARCGIS_REST ×1 (1) |
| Ecuador | `igm_ec` | WMS | CSW ×1 (0), WFS ×2 (232) |
| France | `craig_fr` | WFS, WMS | WMTS ×3 (13) |
| France | `ign_fr` | ATOM, WFS, WMTS | CSW ×1 (0) |
| France | `inrae_avalanches` | WFS | WMTS ×1 (37) |
| Germany | `bkg_de` | WFS, WMTS | WMS ×1 (9) |
| Germany | `ldbv_by` | WMS, WMTS | CSW ×1 (0), WFS ×1 (80) |
| Hungary | `lechner_hu` | WMS | CSW ×1 (0), WFS ×3 (43), WMTS ×3 (4) |
| Iceland | `lmi_is` | WMS, WMTS | CSW ×1 (0), WFS ×1 (497) |
| Italy | `fvg_it` | WFS, WMS | WMTS ×1 (14) |
| Italy | `lombardia_it` | WMS | WMTS ×1 (1) |
| Italy | `trentino_it` | WFS, WMS | CSW ×1 (0) |
| Norway | `kartverket_no` | WMS, WMTS | WFS ×1 (9) |
| Peru | `iiap_pe` | WMS | WFS ×1 (1), WMTS ×1 (1) |
| Poland | `gugik_pl` | WMS, WMTS | CSW ×1 (0) |
| Spain | `aragon_es` | WMS | CSW ×1 (0), WFS ×3 (715) |
| Spain | `euskadi_es` | WMS | CSW ×1 (0) |
| Spain | `icgc_es` | WMS | WFS ×2 (186) |
| Spain | `ign_es` | WMS, WMTS | CSW ×1 (0), WFS ×3 (70) |
| Spain | `navarra_es` | WMS | WFS ×1 (1053) |
| Spain | `oapn_es` | WMS | WFS ×1 (2) |
| Switzerland | `geneve_ch` | WMS | ARCGIS_REST ×1 (1), WMTS ×1 (1) |

No additional protocol found for: `basemap_at`, `stmk_at`, `wien_at`, `lfu_by`, `ktimatologio_gr`, `bolzano_it`, `piemonte_arpa`, `regione_piemonte`, `vda_it`, `pdok_nl`, `nve_no`, `zbgis_sk`, `itacyl_es`, `geodienste_ch`, `slf_ch`, `swisstopo_ch`, `uri_ch`, `valais_ch`.

## Metadata catalogues (CSW) found

| Source | Address | Title |
|---|---|---|
| `aragon_es` | https://idearagon.aragon.es/geonetwork/srv/eng/csw | CATÁLOGO |
| `euskadi_es` | https://www.geo.euskadi.eus/geonetwork/srv/eng/csw | Catálogo de datos del Gobierno Vasco (Servicio web de catálo |
| `gugik_pl` | https://mapy.geoportal.gov.pl/geonetwork/srv/eng/csw |  |
| `idechile_cl` | https://geoportal.cl/csw | GeoNodo Geospatial Catalogue |
| `igm_ec` | https://www.geoportaligm.gob.ec/geonetwork/srv/eng/csw | Catálogo de Datos Geográficos del IGM Ecuador |
| `ign_es` | http://www.idee.es/csw-inspire-idee/srv/spa/csw | IDEE Discovery service |
| `ign_fr` | https://data.geopf.fr/csw | API Géoplateforme - Découverte des métadonnées (CSW) |
| `ldbv_by` | http://geoportal.bayern.de/csw/gdi | My GeoNetwork catalogue |
| `lechner_hu` | https://inspire.lechnerkozpont.hu/geonetwork/srv/eng/csw | Hungarian Geonetwork Catalogue |
| `lmi_is` | https://gis.lmi.is/geonetwork/srv/eng/csw | Lýsigagnagátt |
| `trentino_it` | https://siat.provincia.tn.it/geonetwork/srv/eng/csw | Geocatalogo della Provincia Autonoma di Trento |
| `vorarlberg_at` | https://vogis.cnv.at/geonetwork/srv/eng/csw | VoGIS Metadatenkatalog |

## Other entry points: ArcGIS server directories

Services listed by each ArcGIS host involved, and how many advertise a WMS or WFS extension.

| Host | Services | with WMS | with WFS |
|---|---|---|---|
| https://raster.sitg.ge.ch/arcgis | 352 | 224 | 0 |
| https://kart.nve.no/enterprise | 293 | 43 | 0 |
| https://webgis.arpa.piemonte.it/server | 213 | 85 | 9 |
| https://services1.arcgis.com/rMlsWo8szOzlrpCq/ArcGIS | 125 | 0 | 0 |
| https://sit.vs.ch/arcgis | 66 | 24 | 1 |
| https://ags.cuzk.cz/arcgis2 | 28 | 8 | 0 |
| https://www.cartografia.servizirl.it/arcgis5 | 27 | 6 | 5 |
| https://service.salzburg.gv.at/arcgis | 20 | 10 | 1 |
| https://ags.cuzk.cz/arcgis1 | 16 | 14 | 0 |
| https://ide-energia.minenergia.cl/server | 5 | 1 | 0 |
| https://inspire.cadastre.bg/arcgis | 5 | 4 | 4 |
| https://ags.doris.at/arcgis | 4 | 2 | 1 |

Directories that could not be listed:

- `tirol_at` https://gis.tirol.gv.at/arcgis/rest/services: <urlopen error [Errno 54] Connection reset by peer>
- `arso_si` https://gis.arso.gov.si/arcgis/rest/services: Expecting value: line 3 column 1 (char 2)
- `lombardia_it` https://www.cartografia.servizirl.it/arcgis5/rest/services: skipped: host failed 3 times in a row
- `ooe_at` https://ags.doris.at/arcgis/rest/services: Expecting value: line 1 column 1 (char 0)

## Leads found by search

| Source | Address | Result |
|---|---|---|
| `ign_es` | http://www.idee.es/csw-inspire-idee/srv/spa/csw | answers, 0 layers |
| `ign_es` | https://servicios.idee.es/wfs-inspire/hidrografia | answers, 15 layers |
| `ign_es` | https://servicios.idee.es/wfs-inspire/transportes | answers, 51 layers |
| `ign_es` | https://servicios.idee.es/wfs-inspire/ocupacion-suelo | answers, 4 layers |
| `ldbv_by` | https://geoservices.bayern.de/wfs/v1/ogc_atkis_basisdlm.cgi | answers, 80 layers |
| `ldbv_by` | http://geoportal.bayern.de/csw/gdi | answers, 0 layers |
| `ldbv_by` | https://geoservices.bayern.de/od/wms/dgm/v1/hl | answers, 3 layers |
| `lombardia_it` | https://www.cartografia.servizirl.it/expo/services/gpt/accelerogrammi_def/MapServer/WMSServer | answers, 3 layers |

## Stated terms of use

From the services' own capabilities (fees and access constraints). An empty or generic statement is not a licence.

| Source | Fees | Access constraints |
|---|---|---|
| `agkk_bg` | no conditions apply | None |
| `aragon_es` | None | None |
| `aragon_es` | NONE | NONE |
| `aragon_es` | none | none |
| `basemap_at` | none | https://www.basemap.at |
| `bkg_de` | Die Daten sind urheberrechtlich geschützt. Die Dat | Es gelten keine Zugriffsbeschränkungen |
| `bkg_de` | Die Daten sind urheberrechtlich geschützt. Die Dat | Es gelten keine Zugriffsbeschränkungen. |
| `bolzano_it` | none | none |
| `craig_fr` | None | Les tuiles sont disponibles en opendata sous licence ouverte |
| `craig_fr` | None | Le service est disponible en libre accès |
| `craig_fr` | NONE | NONE |
| `cuzk_cz` | © ČÚZK | https://geoportal.cuzk.gov.cz/Dokumenty/Podminky.html |
| `cuzk_cz` | © ČÚZK | https://geoportal.cuzk.gov.cz/Dokumenty/Podminky.pdf |
| `exea_bg` | NONE | NONE |
| `fvg_it` | NONE | NONE |
| `geodienste_ch` | Für den Bezug des Geodienstes können Kosten anfall | https://geodienste.ch/terms-of-use |
| `gugik_pl` | Korzystanie z usługi danych przestrzennych oznacza | brak ograniczeń |
| `gugik_pl` | Brak opłat | Wykorzystanie usługi nie podlega żadnym ograniczeniom z wyłączeniem automatycznego pobiera |
| `icgc_es` | http://www.icgc.cat/condicions | Copyright |
| `icgc_es` | http://www.icgc.cat/condicions | copyright |
| `icgc_es` | https://www.icgc.cat/conditions | The geographic information in this data set is public and has total access rights (A Level |
| `idechile_cl` | NONE | NONE |
| `igm_ec` | none | none |
| `igm_ec` | NONE | NONE |
| `ign_ar` | none | Se permite buscar, acceder, solicitar, recibir, copiar, analizar, reprocesar, reutilizar y |
| `ign_es` | No se aplican condiciones | CC BY 4.0 scne.es |
| `ign_es` | No se aplican condiciones | CC BY 4.0 ign.es |
| `ign_fr` |  | Conditions Générales d'Utilisation disponibles ici : https://cartes.gouv.fr/cgu |
| `ign_fr` | none | Conditions Générales d'Utilisation disponibles ici : https://cartes.gouv.fr/cgu |
| `iiap_pe` | NONE | NONE |
| `inrae_avalanches` | NONE | NONE |
| `itacyl_es` | None | None |
| `kartverket_no` | Norge digital | Copyright Statens kartverk 2007 |
| `kartverket_no` | Ingen | Ingen |
| `ldbv_by` | kostenfrei | CC BY 4.0 vgl. https://creativecommons.org/licenses/by/4.0/deed.de |
| `ldbv_by` | kostenfrei | Bei der externen Nutzung des Dienstes ist ein Quellenvermerk anzugeben. Für die in den Kac |
| `lechner_hu` | NONE | NONE |
| `lfu_by` | Creative Commons Namensnennung 4.0 International ( | Es gelten keine Zugriffsbeschränkungen. |
| `lfu_by` |  | Creative Commons Namensnennung 4.0 International (CC BY 4.0); Datenquelle: Bayerisches Lan |
| `lfu_by` | Creative Commons Namensnennung 4.0 International ( | Es gelten keine Zugriffsbeschränkungen |
| `lfu_by` |  | Der Datensatz/Dienst steht unter der Lizenz: Creative Commons Namensnennung 4.0 Internatio |
| `lmi_is` | no | https://www.natt.is/en/resources/open-data |
| `lmi_is` | NONE | NONE |
| `navarra_es` | NONE | ES: Creative Commons Reconocimiento 4.0 Internacional (CC BY 4.0 ES) [ https://creativecom |
| `nve_no` | None | NLOD |
| `oapn_es` | Creative Commons — Reconocimiento-CompartirIgual ( | Este servicio se puede usar de modo libre y gratuito en cualquier caso, siempre que se men |
| `ooe_at` | Kostenfrei. | NONE |
| `pdok_nl` | none | none |
| `piemonte_arpa` |  | https://webgis.arpa.piemonte.it/w-metadoc/_Licenze/licenzaCCBY4.0_Geoportale_Arpa_Piemonte |
| `regione_piemonte` | None | none |
| `regione_piemonte` | no conditions apply | None |
| `salzburg_at` | no conditions apply | license |
| `stmk_at` |  | Nutzung gemäß der Lizenz CC BY 4.0 AT (Namensnennung 4.0 Österreich) https://creativecommo |
| `swisstopo_ch` | - | - |
| `trentino_it` | NONE | NONE |
| `uri_ch` | NONE | NONE |
| `vda_it` | conditions unknown | None |
| `vda_it` | None | None |
| `vorarlberg_at` | none |  |
| `wien_at` | https://creativecommons.org/licenses/by/3.0/at/dee | https://data.wien.gv.at/nutzungsbedingungen |
| `zbgis_sk` | bez poplatkov | CC BY Creative Commons Attribution („uvedenie autora“) 4.0 |

## Documents

- link: 990
- pdf-local: 12

Local PDFs (copied to `catalog/documents/`):

| Title | Pages | Size | File |
|---|---|---|---|
| licencias-datos | 10 | 694 KB | `documents/Andes/Chile/licencias-datos.pdf` |
| recomendacion-especificaciones-producto-datos |  | 41 KB | `documents/Andes/Chile/recomendacion-especificaciones-producto-datos.pdf` |
| recomendacion-interoperabilidad-geoespacial |  | 41 KB | `documents/Andes/Chile/recomendacion-interoperabilidad-geoespacial.pdf` |
| recomendacion-interoperabilidad-wms | 14 | 376 KB | `documents/Andes/Chile/recomendacion-interoperabilidad-wms.pdf` |
| recomendacion-licencias-datos-geoespaciales | 10 | 694 KB | `documents/Andes/Chile/recomendacion-licencias-datos-geoespaciales.pdf` |
| recomendacion-metadatos |  | 41 KB | `documents/Andes/Chile/recomendacion-metadatos.pdf` |
| recomendacion-publicacion-informacion-geoespacial | 11 | 782 KB | `documents/Andes/Chile/recomendacion-publicacion-informacion-geoespacial.pdf` |
| Microsoft Word - C032546e.doc | 84 | 1214 KB | `documents/Andes/Peru/ISO_19128.pdf` |
| WMTS Nutzungshinweise | 2 | 281 KB | `documents/Bayern/WMTS_Nutzungshinweise.pdf` |
| newsletter 2023 04 | 2 | 140 KB | `documents/Bayern/newsletter_2023_04.pdf` |
| ASZF WMS WMTS 2024 | 23 | 1868 KB | `documents/Hungary/ASZF_WMS_WMTS_2024.pdf` |
| navod wms wmts qgis | 22 | 1888 KB | `documents/Slovakia/navod_wms_wmts_qgis.pdf` |

Links found in the capabilities (layer metadata links) are recorded but **not downloaded**.

## Seeded services not answering at build time

| Source | Protocol | Address | Error |
|---|---|---|---|
| `arso_si` | WMTS | https://gis.arso.gov.si/arcgis/rest/services/DOF_D96TM_2022_2023_2024/MapServer/ | mismatched tag: line 8, column 25 |
| `arso_si` | WMTS | https://gis.arso.gov.si/arcgis/rest/services/DOF_D96TM_2018_2021/MapServer/WMTS/ | mismatched tag: line 8, column 25 |
| `arso_si` | WMTS | https://gis.arso.gov.si/arcgis/rest/services/Topografske_karte_ARSO_D96TM/MapSer | mismatched tag: line 8, column 25 |
| `arso_si` | WMTS | https://gis.arso.gov.si/arcgis/rest/services/Topografske_karte_ARSO_siva_EPSG385 | mismatched tag: line 8, column 25 |
| `arso_si` | WMTS | https://gis.arso.gov.si/arcgis/rest/services/TOPOGRAFSKA_KARTA_Slovenija_Evropa/ | mismatched tag: line 8, column 25 |
| `arso_si` | WMTS | https://gis.arso.gov.si/arcgis/rest/services/Lidar_hillshade_D96TM/MapServer/WMT | mismatched tag: line 8, column 25 |
| `arso_si` | WMTS | https://gis.arso.gov.si/arcgis/rest/services/Narcis/Barvni_relief_Slovenije/MapS | mismatched tag: line 8, column 25 |
| `gurs_si` | WMS | https://ipi.eprostor.gov.si/wms-si-gurs-dts/ows | HTTP 403 Forbidden: <!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN"> |
| `gurs_si` | WMS | https://ipi.eprostor.gov.si/wms-si-gurs-rpe/ows | HTTP 403 Forbidden: <!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN"> |
| `gurs_si` | WFS | https://ipi.eprostor.gov.si/wfs-si-gurs-rpe/ows | HTTP 403 Forbidden: <!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN"> |
| `gurs_si` | WFS | https://ipi.eprostor.gov.si/wfs-si-gurs-kn/ows | HTTP 403 Forbidden: <!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN"> |
| `swisstopo_ch` | WFS | https://wfs.geo.admin.ch | <urlopen error [Errno 8] nodename nor servname provided, or not known> |
| `tirol_at` | ARCGIS_REST | https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_naturgefahren/Ma | <urlopen error [Errno 54] Connection reset by peer> |
| `tirol_at` | ARCGIS_REST | https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_sport/MapServer | <urlopen error [Errno 54] Connection reset by peer> |
| `tirol_at` | ARCGIS_REST | https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_wald/MapServer | <urlopen error [Errno 54] Connection reset by peer> |
| `tirol_at` | ARCGIS_REST | https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_natur/MapServer | skipped: host failed 3 times in a row |
| `tirol_at` | WMS | https://gis.tirol.gv.at/arcgis/services/Service_Public/terrain/MapServer/WMSServ | skipped: host failed 3 times in a row |
| `tirol_at` | WMS | https://gis.tirol.gv.at/arcgis/services/Service_Public/orthofoto/MapServer/WMSSe | skipped: host failed 3 times in a row |
| `tirol_at` | WMS | https://gis.tirol.gv.at/arcgis/services/Service_Public/euregio/MapServer/WMSServ | skipped: host failed 3 times in a row |
