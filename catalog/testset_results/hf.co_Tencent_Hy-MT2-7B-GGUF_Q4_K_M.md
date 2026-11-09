# Test set results: hf.co/Tencent/Hy-MT2-7B-GGUF:Q4_K_M (mt)

## A1 (level A)

> This web service publishes a map of the municipal boundaries of the region.

Context: service: National mapping portal; group: Administrative boundaries

| | translation |
|---|---|
| fr | Ce service Web publie une carte des limites municipales de la région. |
| it | Questo servizio web pubblica una mappa dei confini comunali della regione. |
| de | Dieser Webdienst stellt eine Karte der Gemeindegrenzen der Region zur Verfügung. |
| es | Este servicio web publica un mapa de los límites municipales de la región. |

## A2 (level A)

> The data are updated every year and can be downloaded free of charge.

Context: service: Open data portal; group: Downloads

| | translation |
|---|---|
| fr | Les données sont mises à jour chaque année et peuvent être téléchargées gratuitement. |
| it | I dati vengono aggiornati ogni anno e possono essere scaricati gratuitamente. |
| de | Die Daten werden jährlich aktualisiert und können kostenlos heruntergeladen werden. |
| es | Los datos se actualizan cada año y pueden descargarse de forma gratuita. |

## A3 (level A)

> The layer shows the main roads and railways of the country.

Context: service: National mapping portal; group: Transport

| | translation |
|---|---|
| fr | Cette couche affiche les principales routes et chemins de fer du pays. |
| it | Questo strato mostra le principali strade e ferrovie del paese. |
| de | Die Schicht zeigt die wichtigsten Straßen und Eisenbahnen des Landes. |
| es | La capa muestra las carreteras principales y los ferrocarriles del país. |

## A4 (level A)

> Click on the map to display the information about the selected object.

Context: service: Regional web map; group: Help

| | translation |
|---|---|
| fr | Cliquez sur la carte pour afficher les informations concernant l’objet sélectionné. |
| it | Fare clic sulla mappa per visualizzare le informazioni sull’oggetto selezionato. |
| de | Klicken Sie auf die Karte, um die Informationen zum ausgewählten Objekt anzuzeigen. |
| es | Haga clic en el mapa para mostrar la información sobre el objeto seleccionado. |

## A5 (level A)

> The service is provided by the national mapping agency.

Context: service: Geodata catalogue; group: About

| | translation |
|---|---|
| fr | Le service est fourni par l’agence nationale de cartographie. |
| it | Il servizio è fornito dall’agenzia nazionale di cartografia. |
| de | Der Service wird von der nationalen Kartierungsbehörde bereitgestellt. |
| es | El servicio es proporcionado por la agencia nacional de cartografía. |

## B1 (level B)

> The relief layer is derived from a 5 m digital elevation model.

Context: service: Elevation WMS; group: Terrain; keywords: DEM; hillshade

Senses to respect:
- **relief**: terrain form shown on the map, not a sculpture or an emotion
- **layer**: map layer of a service, not a geological or physical layer
- **digital elevation model**: established term (DEM)

| | translation |
|---|---|
| fr | La couche de relief est dérivée d’un modèle numérique de dénivelé de 5 m. |
| it | Lo strato del rilievo è ottenuto da un modello digitale del rilievo con risoluzione di 5 m. |
| de | Die Relief-Schicht stammt aus einem 5-m-Digitalen Höhenmodell. |
| es | La capa de relieve se obtiene a partir de un modelo digital de elevación de 5 m. |

## B2 (level B)

> Each sheet of the series covers an area of 10 by 10 km.

Context: service: Topographic map WMTS; group: Map series; keywords: 1:25 000; map series

Senses to respect:
- **sheet**: map sheet of a series (feuille / foglio / Kartenblatt / hoja), not a sheet of paper or a spreadsheet
- **series**: map series

| | translation |
|---|---|
| fr | Chaque feuille de cette série couvre une superficie de 10 par 10 km. |
| it | Ogni foglio della serie copre un’area di 10 per 10 km. |
| de | Jedes Blatt der Serie umfasst ein Gebiet von 10 mal 10 km. |
| es | Cada hoja de la serie cubre un área de 10 por 10 km. |

## B3 (level B)

> The feature class contains the polygons of the protected areas.

Context: service: Environment WFS; group: Protected areas; keywords: INSPIRE; polygons

Senses to respect:
- **feature class**: GIS term: a set of geographic objects of one type, not a film feature or a characteristic
- **polygons**: geometry type

| | translation |
|---|---|
| fr | La classe de features contient les polygones des zones protégées. |
| it | La classe di feature contiene i poligoni delle aree protette. |
| de | Die Feature-Klasse enthält die Polygone der Schutzgebiete. |
| es | La clase de entidades contiene los polígonos de las áreas protegidas. |

## B4 (level B)

> Tiles are cached at each zoom level to speed up the display.

Context: service: Basemap WMTS; group: Technical notes; keywords: cache; zoom

Senses to respect:
- **tiles**: map tiles of a cached pyramid, not floor or roof tiles
- **cached**: stored in advance by the server
- **zoom level**: level of the tile pyramid

| | translation |
|---|---|
| fr | Les tuiles sont mémorisées en cache à chaque niveau de zoom afin d’accélérer l’affichage. |
| it | I tile vengono memorizzati in cache a ciascun livello di zoom per accelerare la visualizzazione. |
| de | Die Tiles werden auf jeder Zoomstufe im Cache gespeichert, um die Anzeige zu beschleunigen. |
| es | Las teselas se almacenan en caché en cada nivel de zoom para acelerar la visualización. |

## B5 (level B)

> The raster is projected in Lambert-93 and resampled with the nearest neighbour method.

Context: service: Orthophoto WMS; group: Processing; keywords: raster; Lambert-93

Senses to respect:
- **raster**: grid-of-cells image data, not a printing or typographic term
- **projected**: cartographic projection, not shown on a screen
- **resampled**: raster resampling
- **nearest neighbour**: resampling method (plus proche voisin / nächster Nachbar ...), not a neighbour in the street

| | translation |
|---|---|
| fr | Le raster est projeté selon le système de projection Lambert-93 et rééchantillonné à l’aide de la méthode du voisin le plus proche. |
| it | Il raster è proiettato secondo il sistema Lambert-93 e ri campionato con il metodo del vicino più prossimo. |
| de | Der Raster wird im Lambert-93-System projiziert und mithilfe der Methode des nächsten Nachbarn neu aufgelöst. |
| es | El raster está proyectado en Lambert-93 y remuestreado con el método de vecino más cercano. |

## C1 (level C)

> Slope and aspect are computed from the DEM, then reclassified into avalanche-prone classes, with the 30° threshold masking the starting zones.

Context: service: Avalanche hazard WMS; group: Terrain analysis; keywords: DEM; slope; avalanche

Senses to respect:
- **aspect**: compass direction a slope faces (exposition / esposizione / Exposition / orientación), not an appearance
- **slope**: terrain gradient in degrees
- **reclassified**: raster reclassification
- **masking**: excluding cells from a raster, not hiding a face
- **starting zones**: avalanche release areas (zones de départ), not the start of a race

| | translation |
|---|---|
| fr | La pente et l’aspect sont calculés à partir du DEM, puis réclassés en catégories sujettes aux avalanches, le seuil de 30° servant à délimiter les zones de départ. |
| it | La pendenza e l’aspetto vengono calcolati a partire dal DEM, per poi essere riclassificati in classi a rischio di valanghe; la soglia dei 30° serve a delimitare le zone di partenza delle valanghe. |
| de | Neigung und Ausrichtung werden aus der DEM berechnet und anschließend in auf Lawinenanfälligkeit eingeteilte Klassen umklassifiziert, wobei die 30°-Schwelle die Ausgangszonen abschirmt. |
| es | La pendiente y el aspecto se calculan a partir del DEM y luego se reclasifican en categorías propensas a aludes; el umbral de 30° sirve para delimitar las zonas iniciales. |

## C2 (level C)

> The shaded relief is draped over the contour lines and the hypsometric tints, which are generalized at small scales.

Context: service: Topographic map WMS; group: Cartographic design; keywords: hillshade; contour lines; generalisation

Senses to respect:
- **shaded relief**: hillshade rendering of terrain (estompage / rilievo ombreggiato / Schummerung / relieve sombreado)
- **draped**: overlaid on another surface layer
- **hypsometric tints**: elevation colour bands
- **generalized**: cartographic generalisation (simplification for scale), not 'made general'
- **small scales**: small scale = large area, little detail (e.g. 1:1,000,000), not a small size

| | translation |
|---|---|
| fr | Le modelé hachuré est superposé aux lignes de contour et aux teintes hypsométriques, qui ont été généralisées à petite échelle. |
| it | Il rilievo ombreggiato viene sovrapposto alle linee di contorno e alle tonalità ipsometriche, che sono state generalizzate su scale ridotte. |
| de | Die schattierten Höhenreliefs werden über die Konturlinien sowie die hypsometrischen Töne gelegt, die in kleineren Maßstäben generalisiert sind. |
| es | El relieve sombreado se superpone sobre las líneas de contorno y los tonos hipsométricos, los cuales han sido generalizados a pequeñas escalas. |

## C3 (level C)

> The layer is queryable, but only the features within the current extent are returned, and attributes flagged as restricted are not exposed.

Context: service: Cadastre WFS; group: Data model; keywords: queryable; attributes; extent

Senses to respect:
- **queryable**: supports feature-info requests
- **features**: geographic objects returned by the service
- **extent**: bounding rectangle of the current map view (emprise / estensione / Ausdehnung / extensión)
- **attributes**: data fields of the objects, not qualities
- **exposed**: published by the service, not displayed to the eye

| | translation |
|---|---|
| fr | La couche est consultable, mais seules les entités situées dans la portée actuelle sont retournées, et les attributs marqués comme restreints ne sont pas affichés. |
| it | Lo strato è queryabile, ma vengono restituiti soltanto i feature compresi nell’estensione attuale, e gli attributi contrassegnati come riservati non vengono visualizzati. |
| de | Die Schicht ist abfragbar, es werden jedoch nur die Objekte innerhalb des aktuellen Gebiets zurückgegeben, und Attribute, die als eingeschränkt markiert sind, werden nicht angezeigt. |
| es | La capa es consultable, pero solo se devuelven los elementos dentro del alcance actual, y los atributos marcados como restringidos no se exponen. |

## C4 (level C)

> Where the footprint of a building straddles two parcels, the building is assigned to the parcel containing its centroid.

Context: service: Cadastre WMS; group: Buildings and parcels; keywords: building footprint; parcel; centroid

Senses to respect:
- **footprint**: ground outline of a building (emprise au sol / impronta / Grundriss / huella), not a footprint on the ground
- **parcels**: cadastral land parcels, not postal parcels
- **centroid**: geometric centre of a polygon
- **straddles**: lies across the boundary of two parcels

| | translation |
|---|---|
| fr | Lorsque la empreinte d’un bâtiment s’étend sur deux parcelles, ce dernier est attribué à la parcelle qui contient son centroid. |
| it | Laddove la superficie occupata da un edificio si estende su due lotti, l’edificio viene assegnato al lotto che contiene il suo centroide. |
| de | Wenn der Gebäudefußabdruck zwei Parzellen umfasst, wird das Gebäude der Parzelle zugeordnet, die seinen Schwerpunkt enthält. |
| es | Cuando la huella de un edificio se extiende sobre dos parcelas, el edificio se asigna a la parcela que contiene su centroide. |

## C5 (level C)

> Snow depth is interpolated between stations by kriging, with the elevation as external drift, and displayed as a graduated symbol in a diverging colour ramp.

Context: service: Snow monitoring WMS; group: Interpolated surfaces; keywords: snow depth; kriging; stations; colour ramp

Senses to respect:
- **stations**: weather or measuring stations, not railway stations
- **kriging**: geostatistical interpolation (krigeage / kriging / Kriging / kriging)
- **external drift**: kriging variant using a covariate, not 'drift' of a boat or a current
- **graduated symbol**: proportional/graduated symbology of a map
- **diverging colour ramp**: two-hue colour scheme around a midpoint

| | translation |
|---|---|
| fr | La profondeur de la neige est interpolée entre les stations au moyen du kriging, l’altitude servant de variable externe, et affichée sous forme de symboles gradués dans une échelle de couleurs divergente. |
| it | La profondità della neve viene interpolata tra le stazioni tramite il metodo del kriging, utilizzando l’altitudine come variabile esterna; viene poi visualizzata sotto forma di simboli graduati all’interno di una scala di colori divergente. |
| de | Die Schneetiefe wird mittels Kriging zwischen den Messstationen interpoliert, wobei die Höhe als externe Varianz herangezogen wird, und als gestuftes Symbol in einer abfallenden Farbskala dargestellt. |
| es | La profundidad de la nieve se interpola entre las estaciones mediante kriging, utilizando la altitud como variable externa, y se muestra como un símbolo graduado en una rampa de colores que se aleja hacia los extremos. |

Total: 202s, 5668 tokens in, 1823 out.
