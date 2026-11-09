# Test set results: hf.co/Qwen/Qwen3-4B-GGUF:Q4_K_M (llm)

## A1 (level A)

> This web service publishes a map of the municipal boundaries of the region.

Context: service: National mapping portal; group: Administrative boundaries

| | translation |
|---|---|
| fr | Ce service publie une carte des limites administratives de la région. |
| it | Questo servizio pubblica un cartogramma dei confini amministrativi della regione. |
| de | Dieser Webdienst veröffentlicht eine Karte der kommunalen Grenzen des Regions. |
| es | Este servicio web publica un mapa de los límites municipales de la región. |

## A2 (level A)

> The data are updated every year and can be downloaded free of charge.

Context: service: Open data portal; group: Downloads

| | translation |
|---|---|
| fr | Les données sont mises à jour chaque année et peuvent être téléchargées gratuitement. |
| it | I dati sono aggiornati ogni anno e possono essere scaricati gratuitamente. |
| de | Die Daten werden jährlich aktualisiert und können kostenlos heruntergeladen werden. |
| es | Los datos se actualizan anualmente y pueden descargarse gratuitamente. |

## A3 (level A)

> The layer shows the main roads and railways of the country.

Context: service: National mapping portal; group: Transport

| | translation |
|---|---|
| fr | Cette couche montre les principales routes et chemins de fer du pays. |
| it | Il strato mostra le principali strade e ferrovie del paese. |
| de | Die Schicht zeigt die Hauptstraßen und Eisenbahnstrecken des Landes. |
| es | La capa muestra las principales carreteras y vías férreas del país. |

## A4 (level A)

> Click on the map to display the information about the selected object.

Context: service: Regional web map; group: Help

| | translation |
|---|---|
| fr | Cliquez sur la carte pour afficher l'information relative à l'objet sélectionné. |
| it | Clicca sulla mappa per visualizzare le informazioni sull'oggetto selezionato. |
| de | Klicken Sie auf die Karte, um Informationen über das ausgewählte Objekt anzuzeigen. |
| es | Haz clic en el mapa para mostrar la información sobre el objeto seleccionado. |

## A5 (level A)

> The service is provided by the national mapping agency.

Context: service: Geodata catalogue; group: About

| | translation |
|---|---|
| fr | Le service est fourni par l'agence nationale de cartographie. |
| it | Il servizio è fornito dall'agenzia nazionale di cartografia. |
| de | Der Dienst wird vom staatlichen Kartenamt bereitgestellt. |
| es | El servicio está proporcionado por la agencia nacional de cartografía. |

## B1 (level B)

> The relief layer is derived from a 5 m digital elevation model.

Context: service: Elevation WMS; group: Terrain; keywords: DEM; hillshade

Senses to respect:
- **relief**: terrain form shown on the map, not a sculpture or an emotion
- **layer**: map layer of a service, not a geological or physical layer
- **digital elevation model**: established term (DEM)

| | translation |
|---|---|
| fr | La couche d'altitude est dérivée d'un modèle numérique d'altitude de 5 m. |
| it | Il layer di relievo è derivato da un modello digitale d'altitudine di 5 m. |
| de | Die Reliefschicht leitet sich aus einem 5 m digitalen Höhenmodell ab. |
| es | La capa de relieve se deriva de un modelo digital de elevación de 5 m. |

## B2 (level B)

> Each sheet of the series covers an area of 10 by 10 km.

Context: service: Topographic map WMTS; group: Map series; keywords: 1:25 000; map series

Senses to respect:
- **sheet**: map sheet of a series (feuille / foglio / Kartenblatt / hoja), not a sheet of paper or a spreadsheet
- **series**: map series

| | translation |
|---|---|
| fr | Chaque feuille de la série couvre une surface de 10 par 10 km. |
| it | Ogni foglio della serie copre un'area di 10 x 10 km. |
| de | Jede Blattgröße der Serie umfasst eine Fläche von 10 x 10 km. |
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
| de | Die Merkmale der Funktionseinheit umfassen die Polygone der geschützten Gebiete. |
| es | La clase de características contiene los polígonos de las áreas protegidas. |

## B4 (level B)

> Tiles are cached at each zoom level to speed up the display.

Context: service: Basemap WMTS; group: Technical notes; keywords: cache; zoom

Senses to respect:
- **tiles**: map tiles of a cached pyramid, not floor or roof tiles
- **cached**: stored in advance by the server
- **zoom level**: level of the tile pyramid

| | translation |
|---|---|
| fr | Les tuiles sont cachées à chaque niveau de zoom pour accélérer l'affichage. |
| it | I tile vengono memorizzati in cache a ogni livello di zoom per accelerare la visualizzazione. |
| de | Die Tiles werden bei jedem Zoomniveau im Cache gespeichert, um die Anzeige zu beschleunigen. |
| es | Los tiles se almacenan en caché en cada nivel de zoom para acelerar la visualización. |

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
| fr | Le maillage est projeté dans Lambert-93 et résamplé avec la méthode du voisin le plus proche. |
| it | Il raster è proiettato nel sistema Lambert-93 e riassemblato con il metodo del vicino più vicino. |
| de | Der Raster ist in Lambert-93 projiziert und mit der Nahestem-Nachbarn-Methode über采样. |
| es | El raster está proyectado en Lambert-93 y resampliado con el método del vecino más cercano. |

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
| fr | La pente et l'aspect sont calculés à partir du DEM, puis réclassés en classes propices aux glissements de terrain, avec le seuil de 30° masquant les zones de départ. |
| it | La pendenza e l'aspetto sono calcolate dal DEM, poi riclassificate in classi a rischio di scivolamento, con il limite del 30° che maschera le aree di partenza. |
| de | Die Steigung und der Aspekt werden aus dem DEM berechnet, dann in Klassen für Lawinengefährdung recodiert, wobei die 30°-Schwelle die Startzonen versteckt. |
| es | La pendiente y el aspecto se calculan a partir del DEM, luego se recategorizan en clases propensas a la avalancha, con el umbral de 30° que oculta las zonas de partida. |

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
| fr | Le relief ombré est superposé aux lignes de contour et aux teintes hypsométriques, qui sont généralisées à petite échelle. |
| it | Il relief ombreggiato è sovrapposto alle linee di contorno e ai colori iposmetrici, che sono generalizzati a piccola scala. |
| de | Die schattierte Reliefebene ist über die Konturlinien und die Hypsometrie-Töne abgelegt, die bei kleiner Skala allgemeinisiert werden. |
| es | La relieve sombreado está colgado sobre las líneas de contorno y los tonos hiposémicos, que se generalizan a pequeñas escalas. |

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
| fr | Cette couche est requérable, mais uniquement les entités situées dans la portée actuelle sont renvoyées, et les attributs marqués comme restreints ne sont pas exposés. |
| it | Il strato è queryabile, ma solo le entità all'interno dell'estensione corrente vengono restituite, e gli attributi contrassegnati come restrittivi non sono esposti. |
| de | Die Schicht ist abfragbar, aber nur die Features innerhalb des aktuellen Umfangs werden zurückgegeben, und Attribute, die als eingeschränkt markiert sind, werden nicht offengelegt. |
| es | La capa es consultable, pero solo las entidades dentro del alcance actual se devuelven, y los atributos marcados como restringidos no se exponen. |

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
| fr | Lorsque le footprint d'un bâtiment traverse deux parcellules, le bâtiment est attribué à la parcellule contenant son centre. |
| it | Dove il footprint di un edificio interseca due parcelle, l'edificio è assegnato alla parcello contenente il suo centroide. |
| de | Wo der Gebäudefußprint zwei Parzellen überlappt, wird das Gebäude der Parzelle zugewiesen, die seinen Centroid enthält. |
| es | Donde el footprint de un edificio cruza dos parcelas, el edificio se asigna a la parcela que contiene su centroide. |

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
| fr | La profondeur de neige est interpolée entre les stations par krigeage, avec l'altitude en tant qu'effet externe, et affichée sous forme de symbole gradué sur une palette de couleurs divergente. |
| it | La profondità del neve è interpolata tra le stazioni mediante kriging, con l'altitudine come variabile esterna, e visualizzata come simbolo graduato in una scala di colori divergente. |
| de | Schneehöhe wird durch Kriging zwischen Stationen interpoliert, wobei die Höhe als externes Drift-Attribut verwendet wird, und wird als graduierter Symbolstil in einem divergierenden Farbskalen abgebildet. |
| es | La profundidad del nieve se interpola entre estaciones mediante kriging, con la elevación como dato externo, y se muestra como símbolo graduado en una paleta de colores divergente. |

Total: 67s, 6548 tokens in, 1700 out.
