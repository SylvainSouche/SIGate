# Document discovery notes, round 2

Method: one to four WebSearch queries per provider (domain-restricted where possible, in the local language), plus WebFetch on a handful of hub pages. Nothing was downloaded. Only addresses seen in search results or fetched pages are listed in doc_leads_round2.txt. Search results are summaries produced by the tool, so licence statements below are leads to verify, not confirmed facts.

**fvg_it (Friuli Venezia Giulia).** Searched IRDAT metadata, licence and CTRN specs; fetched the regional cartographic-bases pages. Found the IRDAT catalogue, two metadata/catalogue guide PDFs, a Word list of WMS addresses, a CTRN 1:5000 classes-and-symbology PDF, and the IODL 2.0 licence (regional default). Unknown: per-dataset product specifications are inside the catalogue records, not reachable as documents; no standalone WFS guide.

**uri_ch (Kanton Uri).** Searched geoinformation, terms and data models. Found the Geo Uri guide page, OEREB data-model page (model documentation and INTERLIS files), the Nutzungsplanung data-model PDF and the cantonal geoinformation ordinance. No terms-of-use page for GEO.UR found; an AGB.pdf was only mentioned in a search summary without a seen URL.

**bolzano_it (Suedtirol).** Found the geodienste page (WMS/WFS/WMTS/CSW endpoints, CC0 default), GIS tools and documentation hub, MapView info, Open Data Portal service listings. The PDF "Nutzungsbedingungen der kartografischen Netzdienste" is named in the open data portal but its direct link was not seen; crawl the portal listings. A Geoservices.zip with QGIS connections exists but was excluded.

**wien_at (Stadt Wien).** Found OGD terms (CC BY 4.0), the GeoWebServices page and the OGD hub. No dataset-description documents or WMS/WFS handbook found; GetCapabilities documents carry the licence link.

**igm_ec (IGM Ecuador).** Best-documented provider. Technical documents hub lists the object catalogue v2.0 (2025, XLSX), its resolution and official gazette PDFs, older catalogues, extraction-size annex and memo, plus a normalisation hub with specifications by scale and manuals. Some downloads are on a Nextcloud share (not listed). A PEM metadata profile is a ZIP (excluded).

**ign_ar (IGN Argentina).** Found Capas SIG, Geoservicios OGC, object catalogue page, technical-documentation pages and open-data page. The object catalogue document and licence text were not seen directly; pages may be partly dynamic.

**craig_fr (CRAIG).** Found GeoFlux page, GeoCat catalogue, subscription formulas, altimetry page. No CRAIG-specific terms of use document found; licences are per dataset (Etalab, IGN licences for SCAN products).

**zbgis_sk (ZBGIS).** Found ZBGIS download page, data page, metadata information system, a QGIS WMS/WMTS guide PDF, an orthophoto technical report PDF, and a geoportal.sk terms PDF. Current free/paid split for WFS unverified; no object catalogue document seen.

**trentino_it (Provincia di Trento).** Found the Geocartographic Portal, WMS operating guide page, licence pages for CTP and LiDAR, Geocatalogo. No WFS guide or consolidated product specification found. The portal is an old server.pt platform, so links may be outdated.

**regione_piemonte.** Found BDTRE pages (the geoportale.piemonte.it/cms link redirects to igr.piemonte.it), the 2021 edition news page and the metadata catalogue. The "Istruzioni operative WFS" document and BDTRE specifications were mentioned but no direct links seen; the IGR site is probably JavaScript-driven.

**kartverket_no.** Found terms of use for open data, 2025 approval-criteria PDF (product specification requirements), delivery guide PDF, technology framework document, catalogue entries. Individual product specifications live in the Geonorge register; not enumerated.

**vda_it (Valle d'Aosta).** Found the SCT geoportal open data, download and database pages, a regional open-data guideline PDF, and licence pages (CC0, CC BY, CC BY-NC per product). No product-level specification documents seen; they are attached to downloads.

**inrae_avalanches.** Found the avalanches.fr CLPA presentation and data pages, a 2004 CLPA guide for elected officials (PDF), data.gouv.fr dataset page, HAL paper. No WFS notice or explicit licence; data.gouv.fr lists "licence not specified". Contact given as clpa@inrae.fr.

**geodienste_ch.** Found operating terms, service overview, version overview, API docs, specification pages per service, FAQ (Atlassian wiki), eCH-0056 standard. No PDFs directly; specifications are HTML pages per offering.

**idechile_cl.** Good: technical-documents hub, standards page, product specification 2023 page and PDFs for WMS recommendation, metadata and ISO/TC 211. A licences recommendation is mentioned but its URL was not seen.

**ldbv_by.** Good for terms: OpenData terms page, two PDF terms documents, usage rights page, FAQ, data notes page, service pages. Product information sheets (Produktinformationen) not individually located.

**euskadi_es.** Found geoEuskadi standard-services pages and WMS dataset sheets (CC BY). No WFS-specific terms or specification document.

**ign_es (IDEE/CNIG).** Good: WMS/WMTS usage guide PDF, WMS 1.3.0 document, CartoCiudad specification and web-services PDFs, WFS presentation, publish-services platform, download centre. No single terms page; CC BY 4.0 per metadata record.

**exea_bg.** Weak. Only a test-site page of ExEA information systems; searches returned no ExEA geodata documentation. Added the national INSPIRE portal (run by the cadastre agency) as a related lead.

**energia_cl.** Found explorers pages, wind explorer guide PDF (2018), renewable potentials report PDF, IDE Energia layer-viewer access page. No metadata/licence document for the IDE Energia layers.

**ooe_at.** Found DORIS terms, download page (CC BY 4.0), INSPIRE page, open data page, example metadata catalogue record. No WMS/WFS handbook; metadata catalogue is a separate app.

**lechner_hu.** Found WMS/WMTS service page, terms PDFs (2020 and 2025), price list PDF, data catalogue. No WFS-specific document.

**nve_no.** Found product sheet PDFs for avalanche susceptibility maps, NVE metadata theme page, external report, map-services pages (NLOD). No WFS documentation.

**itacyl_es.** Found OGC services (agroclimatic atlas), soils portal maps, aerial photo download page, a Junta IDECyL record. No dedicated licence for soil maps.

**agkk_bg.** Found WMS access service description (service 8002, paid and per-request), site terms, regulations PDFs on cadastral map content and information systems. No WFS documentation or reuse licence.

**vorarlberg_at.** Found VoGIS data-use page (CC BY 4.0), a VOGIS metadata record, and the OGD terms link (taken from record text; URL seen in summary only, treat as lead). No handbook.

**piemonte_arpa.** Found geoportal WMS/WFS services page, thematic pages, an Arpa PDF (title not known). Licence PDF (CC BY 4.0) referenced in a capabilities document but link not seen.

**valais_ch.** Found a geodienste procedure PDF, geocat.ch metadata record, cantonal law and ordinance pages. Cantonal terms of use on vs.ch not located directly; data models not found.

**bkg_de.** Found licence template PDFs and federal-user terms PDFs, the Geodatenzentrum, MIS and a DLM1000 WFS page. Product data sheets not located individually.

**lfu_by.** Found UmweltAtlas terms, map services pages, geohazard notes PDF, geodata-service detail example, soil product order info. No consolidated WFS data description.

**salzburg_at.** Found SAGIS download, geodata pages, liability/copyright page, structure-change notice, a land-use planning interface PDF. No single licence text.

**cuzk_cz.** Found WMS/WMTS intros, WFS ZABAGED service sheet, WMS metadata, FAQ. The "Zasady uzivani dat a sluzeb ZU" terms page was referred to but not seen as a URL. Geoportal URLs include session tokens in some results; I used the cleaner ones where available.

**basemap_at.** Good: fact sheet, user handbook, QGIS integration guide, URL migration notice (PDFs), site with licence, geoland.at services.

**pdok_nl.** Found FAQ pages and the Producten- en Diensten Catalogus PDFs. Licences live in the national geo-register (not reached).

**lombardia_it.** Only portal pages (OGC services, services, search). DBT specifications mentioned but no link seen; portal likely dynamic.

**iiap_pe.** Interoperability pages for the viewers, SIAMAZONIA maps page, one technical document PDF. No licence or specification documents.

**oapn_es.** Found WMS, download and boundaries pages on MITECO, a methodology PDF (2023). Licence text on the layers not located.

**slf_ch.** Found data service page (CC BY 4.0), bulletin API doc, accident data pages, EnviDat dataset (ODbL noted), destructive avalanche database page.

**geneve_ch (SITG).** Good terms: conditions of use, new conditions notice, catalogue, open-data report PDF. Dataset pages carry documentation links but were not enumerated.

**gugik_pl.** Found BDOT10k pages, products page, GML schema news, a procurement-specification PDF. No official licence or product specification link seen.

**ktimatologio_gr.** Found terms page, maps, INSPIRE service pages, WMS example. An INSPIRE user guide PDF was named (ktimanet.gr/geoportal/HC_Geoportal_User_Guide.pdf) but its full URL was seen only as a fragment in a summary, so not listed.

**stmk_at.** Found OGD interfaces, work maps and downloads page, GIS-Steiermark pages, order page, geodata catalogue. No PDF documents.

**arso_si.** Found licence/terms statements (CC BY 4.0), WFS dataset page on OPSI, resources and atlas. Documentation of services limited to OPSI resources.

**gurs_si.** Found e-prostor public access page and metadata records for public WMS, WFS and WMTS. Layer schemas not found.

**geonorge_no.** Good: services/API usage page, WFS guide PDF, metadata guide PDF, guides hub, access/licence page.

**tirol_at.** Good: services integration guide PDF, tirisMaps terms PDF, geodata page, news, video/FAQ page.

Sites that blocked or failed: no site refused a fetch. WebFetch redirected geoportale.piemonte.it (cross-host) and was followed to igr.piemonte.it with little result. Two searches initially failed because of duplicate domain entries and were rerun.
